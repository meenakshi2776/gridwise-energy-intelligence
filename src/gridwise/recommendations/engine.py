"""Suggestions that follow from the user's own figures.

Every rule needs evidence before it fires, and quotes that evidence. If nothing in
the data stands out, the list is empty and the app says so.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from gridwise.anomaly_detection.billing import Finding
from gridwise.bill_analysis import compare
from gridwise.bill_analysis.tariff import Tariff, estimate_bill, saving_to_next_slab

NOTICEABLE = 0.10
ALWAYS_ON = ("fridge", "refrigerator", "freezer", "router", "modem", "cctv", "camera")
COOLING = ("air con", "ac ", "a/c", "cooler")


@dataclass
class Suggestion:
    title: str
    evidence: str
    action: str
    basis: str  # "bills", "daily readings" or "appliance estimates"
    priority: int


def _bill_rules(bills: pd.DataFrame, findings: list[Finding], money) -> list[Suggestion]:
    out = []
    latest = bills.iloc[-1]
    recent = [f for f in findings if f.start == latest["period_start"] and f.direction == "high"]
    if recent:
        out.append(Suggestion(
            "Look into your latest bill first",
            f"{recent[0].what_changed} {recent[0].how_unusual}",
            "Read the meter today and compare it with the closing reading on the bill. If they do not line up, ask your provider to check the reading.",
            "bills", 1,
        ))

    last_year = compare.year_earlier(bills)
    previous = compare.previous_period(bills)
    if not recent and last_year and last_year.percent_change is not None and last_year.percent_change >= NOTICEABLE:
        extra = last_year.per_day_change * latest["days"]
        out.append(Suggestion(
            "You are using more than this time last year",
            f"{latest['kwh_per_day']:.1f} kWh a day now against {last_year.other['kwh_per_day']:.1f} a year ago ({last_year.percent_change:+.0%}), about {extra:.0f} extra units this period.",
            "The season is the same, so look for what is new since then: an appliance, longer hours, or more people at home.",
            "bills", 2,
        ))
    elif not recent and previous and previous.percent_change is not None and previous.percent_change >= NOTICEABLE and not last_year:
        out.append(Suggestion(
            "Use went up since your last bill",
            f"Daily use rose from {previous.other['kwh_per_day']:.1f} to {latest['kwh_per_day']:.1f} kWh ({previous.percent_change:+.0%}).",
            "There is no bill from a year ago to rule out the season. Note the meter reading weekly this month to see whether it stays high.",
            "bills", 2,
        ))

    paid = bills[(bills["bill_amount"] > 0) & (bills["units_kwh"] > 0)]
    if len(paid) >= 2 and paid.index[-1] == bills.index[-1]:
        rate = paid["bill_amount"] / paid["units_kwh"]
        change = rate.iloc[-1] / rate.iloc[-2] - 1
        if change >= 0.08:
            out.append(Suggestion(
                "Each unit cost more on your latest bill",
                f"The bill works out at {money(rate.iloc[-1], 2)} a unit, up from {money(rate.iloc[-2], 2)} ({change:+.0%}).",
                "Compare the charges on the two bills line by line. A higher slab, a revised rate, arrears or a one-off charge would each show up there.",
                "bills", 2,
            ))

    if len(bills) >= 12:
        year = bills.tail(12)
        # One-off spikes are covered above and should not pass for a season.
        year = year[~year["period_start"].isin({f.start for f in findings if f.direction == "high"})]
        top = year.nlargest(3, "kwh_per_day")
        rest = year.drop(top.index)
        ratio = top["kwh_per_day"].mean() / rest["kwh_per_day"].mean() if rest["kwh_per_day"].mean() else 0
        if ratio >= 1.3:
            names = ", ".join(f"{d:%B}" for d in top.sort_values("period_start")["period_start"])
            out.append(Suggestion(
                "Plan ahead for your heavy months",
                f"{names} averaged {top['kwh_per_day'].mean():.1f} kWh a day, against {rest['kwh_per_day'].mean():.1f} in the other months.",
                "Service cooling or heating equipment before those months and set money aside, since that is where most of the variation in your bills comes from.",
                "bills", 3,
            ))
    return out


def _tariff_rules(bills: pd.DataFrame, tariff: Tariff, money) -> list[Suggestion]:
    latest = bills.iloc[-1]
    near = saving_to_next_slab(latest["units_kwh"], tariff, int(latest["days"]))
    if not near or near[2] <= 0:
        return []
    limit, cut, saved = near
    return [Suggestion(
        "You are just over a slab limit",
        f"Your latest bill used {latest['units_kwh']:.0f} units. The slab ends at {limit:g}.",
        f"Using {cut:.0f} fewer units, about {cut / latest['days']:.1f} a day, would lower the estimate by {money(saved)}.",
        "bills", 1,
    )]


def _daily_rules(daily: pd.Series) -> list[Suggestion]:
    recent = daily.dropna().tail(90)
    if len(recent) < 28 or recent.mean() <= 0:
        return []
    out = []
    floor = float(np.percentile(recent, 5))
    if floor / recent.mean() >= 0.6:
        out.append(Suggestion(
            "A lot of your use never switches off",
            f"Even your lightest days use {floor:.1f} kWh, {floor / recent.mean():.0%} of an average day.",
            "Switch things off at the wall one at a time overnight and watch the meter to find what keeps running.",
            "daily readings", 2,
        ))
    weekend = recent[recent.index.dayofweek >= 5].mean()
    weekday = recent[recent.index.dayofweek < 5].mean()
    if weekday > 0 and weekend / weekday - 1 >= 0.15:
        out.append(Suggestion(
            "Weekends are your heavy days",
            f"Weekends average {weekend:.1f} kWh a day against {weekday:.1f} on weekdays.",
            "Look at what runs only at weekends, such as laundry, cooking or heating water, and combine loads where you can.",
            "daily readings", 3,
        ))
    return out


def _appliance_rules(appliances: pd.DataFrame, tariff: Tariff | None, bills: pd.DataFrame, money) -> list[Suggestion]:
    out = []
    total = appliances["kWh per month"].sum()
    if total <= 0:
        return out
    adjustable = appliances[
        ~appliances["Appliance"].str.lower().str.contains("|".join(ALWAYS_ON), regex=True)
        & (appliances["Hours per day"] >= 1.5)
    ]
    if not adjustable.empty:
        top = adjustable.iloc[0]
        saved_units = top["Watts"] * top["Quantity"] * top["Days per month"] / 1000
        worth = ""
        if tariff:
            before = estimate_bill(total, tariff).total
            worth = f", or roughly {money(before - estimate_bill(total - saved_units, tariff).total)}"
        cooling = any(word in f"{top['Appliance'].lower()} " for word in COOLING)
        extra = " Raising the set temperature or using a fan alongside can make the shorter hours comfortable." if cooling else ""
        out.append(Suggestion(
            f"Cut one hour a day from: {top['Appliance']}",
            f"By your entries it uses about {top['kWh per month']:.0f} kWh a month, {top['Share']:.0%} of the appliances you listed.",
            f"One hour less each day would save about {saved_units:.0f} units a month{worth}.{extra}",
            "appliance estimates", 2,
        ))
    if not bills.empty:
        actual = bills["kwh_per_day"].iloc[-1] * 30
        if actual > 0 and total < 0.7 * actual:
            out.append(Suggestion(
                "Your appliance list does not explain the bill yet",
                f"The list adds up to {total:.0f} kWh a month and your latest bill runs at about {actual:.0f}.",
                "Add what is missing, starting with anything that heats, cools or pumps water. Check the hours for the largest entries.",
                "appliance estimates", 3,
            ))
        elif actual > 0 and total > 1.3 * actual:
            out.append(Suggestion(
                "Your appliance estimates look too high",
                f"The list adds up to {total:.0f} kWh a month and your latest bill runs at about {actual:.0f}.",
                "Lower the hours for items that cycle on and off, such as fridges, air conditioners and water heaters.",
                "appliance estimates", 3,
            ))
    return out


def recommend(
    bills: pd.DataFrame,
    findings: list[Finding],
    daily: pd.Series | None = None,
    appliances: pd.DataFrame | None = None,
    tariff: Tariff | None = None,
    money=lambda value, places=0: f"{value:,.{places}f}",
) -> list[Suggestion]:
    out: list[Suggestion] = []
    if not bills.empty:
        out += _bill_rules(bills, findings, money)
        if tariff:
            out += _tariff_rules(bills, tariff, money)
    if daily is not None:
        out += _daily_rules(daily)
    if appliances is not None and not appliances.empty:
        out += _appliance_rules(appliances, tariff, bills, money)
    return sorted(out, key=lambda s: s.priority)
