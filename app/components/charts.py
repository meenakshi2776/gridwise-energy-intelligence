"""Plotly charts. One blue for data, amber for flagged points, grey for context."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

INK, MUTED, GRID = "#16323E", "#5B6F77", "#DDE4E6"
BLUE, AMBER, CONTEXT = "#1F6F9E", "#B45F06", "#A9B7BB"
DAY_MS = 86_400_000


def _style(figure: go.Figure, y_title: str, height: int = 330, legend: bool = False) -> go.Figure:
    figure.update_layout(
        height=height, margin=dict(l=8, r=8, t=30 if legend else 12, b=8),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Barlow, sans-serif", size=14, color=INK), showlegend=legend,
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0), bargap=0.25,
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=GRID, font=dict(family="Barlow, sans-serif", color=INK, size=14)),
    )
    figure.update_xaxes(showgrid=False, linecolor=GRID, tickfont=dict(color=MUTED), automargin=True)
    figure.update_yaxes(title=dict(text=y_title, font=dict(color=MUTED)), gridcolor=GRID, zeroline=False,
                        tickfont=dict(color=MUTED), rangemode="tozero", automargin=True)
    return figure


def show(figure: go.Figure, key: str) -> None:
    st.plotly_chart(figure, width="stretch", key=key, config={"displayModeBar": False, "scrollZoom": False})


def _periods(bills: pd.DataFrame) -> list[str]:
    return [f"{a:%d %b %Y} to {b:%d %b %Y}" for a, b in zip(bills["period_start"], bills["period_end"])]


def period_bars(bills: pd.DataFrame, column: str, y_title: str, hover: str, flagged=()) -> go.Figure:
    middle = bills["period_start"] + (bills["period_end"] - bills["period_start"]) / 2
    colours = [AMBER if start in flagged else BLUE for start in bills["period_start"]]
    figure = go.Figure(go.Bar(
        x=middle, y=bills[column], width=bills["days"] * DAY_MS * 0.78,
        marker=dict(color=colours, cornerradius=3), customdata=_periods(bills),
        hovertemplate=f"%{{customdata}}<br>{hover}<extra></extra>",
    ))
    return _style(figure, y_title)


def trend(bills: pd.DataFrame) -> go.Figure:
    middle = bills["period_start"] + (bills["period_end"] - bills["period_start"]) / 2
    figure = go.Figure()
    figure.add_scatter(x=middle, y=bills["kwh_per_day"], name="Each bill", mode="lines+markers",
                       line=dict(color=BLUE, width=2), marker=dict(size=8 if len(bills) < 25 else 5), customdata=_periods(bills),
                       hovertemplate="%{customdata}<br>%{y:.1f} kWh a day<extra></extra>")
    rolling = bills["kwh_per_day"].rolling(3).mean()
    show_average = len(bills) >= 6
    if show_average:
        figure.add_scatter(x=middle, y=rolling, name="Average of last three", mode="lines",
                           line=dict(color=CONTEXT, width=3), hovertemplate="%{y:.1f} kWh a day<extra></extra>")
        figure.data = figure.data[::-1]
    return _style(figure, "kWh a day", legend=show_average)


def daily_line(daily: pd.Series, flagged: pd.DataFrame | None = None) -> go.Figure:
    figure = go.Figure(go.Scatter(
        x=daily.index, y=daily, name="Daily use", mode="lines", line=dict(color=BLUE, width=1.6),
        hovertemplate="%{x|%a %d %b %Y}<br>%{y:.1f} kWh<extra></extra>",
    ))
    marked = flagged is not None and not flagged.empty
    if marked:
        figure.add_scatter(
            x=flagged.index, y=flagged["units_kwh"], name="Unusual day", mode="markers",
            marker=dict(color=AMBER, size=10, symbol="diamond", line=dict(color="#FBFCFC", width=1.5)),
            customdata=flagged["typical"],
            hovertemplate="%{x|%a %d %b %Y}<br>%{y:.1f} kWh, typical %{customdata:.1f}<extra></extra>",
        )
    return _style(figure, "kWh", legend=marked)


def distribution(values: pd.Series, unit: str) -> go.Figure:
    figure = go.Figure(go.Histogram(
        x=values.dropna(), nbinsx=min(30, max(6, len(values) // 3)), marker=dict(color=BLUE, cornerradius=2),
        hovertemplate="%{x} kWh a day<br>%{y} " + unit + "<extra></extra>",
    ))
    figure = _style(figure, f"Number of {unit}", height=300)
    figure.update_layout(bargap=0.04)
    figure.update_xaxes(title=dict(text="kWh a day", font=dict(color=MUTED)))
    return figure


def years(bills: pd.DataFrame) -> go.Figure:
    """Each year as a line, with the latest in blue and earlier ones in grey."""
    frame = bills.assign(year=bills["period_start"].dt.year, month=bills["period_start"].dt.month)
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    figure, latest = go.Figure(), frame["year"].max()
    for year, group in frame.groupby("year"):
        line = group.groupby("month")["kwh_per_day"].mean().reindex(range(1, 13))
        colour = BLUE if year == latest else CONTEXT
        figure.add_scatter(
            x=months, y=line, name=str(year), mode="lines+markers",
            line=dict(color=colour, width=3 if year == latest else 1.8), marker=dict(size=6),
            hovertemplate=f"%{{x}} {year}<br>%{{y:.1f}} kWh a day<extra></extra>",
        )
    return _style(figure, "kWh a day")


def forecast(bills: pd.DataFrame, result) -> go.Figure:
    recent = bills.tail(13)
    labels = [f"{d:%b %y}" for d in recent["period_start"]]
    figure = go.Figure(go.Bar(
        x=labels, y=recent["units_kwh"], name="Past bills", marker=dict(color=CONTEXT, cornerradius=3),
        customdata=_periods(recent), hovertemplate="%{customdata}<br>%{y:,.0f} kWh<extra></extra>",
    ))
    figure.add_bar(
        x=[f"{result.period_start:%b %y}"], y=[result.units], name="Forecast", marker=dict(color=BLUE, cornerradius=3),
        error_y=dict(type="data", symmetric=False, array=[result.high - result.units],
                     arrayminus=[result.units - result.low], color=INK, thickness=1.6, width=7),
        hovertemplate=f"Forecast %{{y:,.0f}} kWh<br>Range {result.low:,.0f} to {result.high:,.0f}<extra></extra>",
    )
    figure = _style(figure, "kWh", legend=True)
    figure.update_layout(barmode="overlay")
    return figure


def horizontal(labels: list[str], values: list[float], texts: list[str], x_title: str) -> go.Figure:
    figure = go.Figure(go.Bar(
        x=values, y=labels, orientation="h", text=texts, textposition="outside", cliponaxis=False,
        marker=dict(color=BLUE, cornerradius=3), hovertemplate="%{y}<br>%{text}<extra></extra>",
    ))
    figure = _style(figure, "", height=70 + 42 * len(labels))
    figure.update_yaxes(autorange="reversed", showgrid=False, title=None)
    figure.update_xaxes(title=dict(text=x_title, font=dict(color=MUTED)), showgrid=True, gridcolor=GRID,
                        range=[0, max(values) * 1.25 if max(values) else 1])
    return figure
