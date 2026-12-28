"""User-configured tariffs and bill estimates. No provider's rates are built in."""

from dataclasses import dataclass, field


class TariffError(ValueError):
    """The tariff is not usable. The message is shown to the user."""


@dataclass(frozen=True)
class Slab:
    upto: float | None  # None marks the open-ended last slab
    rate: float


@dataclass(frozen=True)
class Tariff:
    slabs: tuple[Slab, ...]
    fixed: float = 0.0
    other: float = 0.0
    percent: float = 0.0
    telescopic: bool = True

    @classmethod
    def flat(cls, rate: float, **kwargs) -> "Tariff":
        return cls(slabs=(Slab(None, rate),), **kwargs)

    def __post_init__(self):
        if not self.slabs:
            raise TariffError("Add at least one rate.")
        if any(slab.rate < 0 for slab in self.slabs):
            raise TariffError("Rates cannot be negative.")
        if min(self.fixed, self.other, self.percent) < 0:
            raise TariffError("Charges cannot be negative.")
        limits = [slab.upto for slab in self.slabs]
        if limits[-1] is not None or None in limits[:-1]:
            raise TariffError("Leave the upper limit blank on the last slab, and only there.")
        closed = limits[:-1]
        if any(limit <= 0 for limit in closed) or any(b <= a for a, b in zip(closed, closed[1:])):
            raise TariffError("Slab limits must be above zero and increase from one row to the next.")


@dataclass
class Estimate:
    units: float
    energy: float
    fixed: float
    other: float
    percent_amount: float
    lines: list[tuple[str, float, float, float]] = field(default_factory=list)

    @property
    def total(self) -> float:
        return self.energy + self.fixed + self.other + self.percent_amount


def billing_months(days: int | None) -> int:
    """Slab limits and fixed charges are monthly, so a 60-day bill counts as two."""
    return max(1, round(days / 30.44)) if days else 1


def estimate_bill(units: float, tariff: Tariff, days: int | None = None) -> Estimate:
    if units < 0:
        raise TariffError("Units cannot be negative.")
    months = billing_months(days)
    lines, lower = [], 0.0
    for slab in tariff.slabs:
        upper = float("inf") if slab.upto is None else slab.upto * months
        label = f"Above {lower:g}" if upper == float("inf") and lower else (
            "All units" if upper == float("inf") else f"{lower:g} to {upper:g}"
        )
        if tariff.telescopic:
            in_slab = max(0.0, min(units, upper) - lower)
            if in_slab > 0:
                lines.append((label, in_slab, slab.rate, in_slab * slab.rate))
        elif units <= upper:
            lines.append((f"All units at the '{label}' rate", units, slab.rate, units * slab.rate))
            break
        lower = upper
    energy = sum(line[3] for line in lines)
    fixed, other = tariff.fixed * months, tariff.other * months
    percent_amount = (energy + fixed) * tariff.percent / 100
    return Estimate(units, energy, fixed, other, percent_amount, lines)


def saving_to_next_slab(units: float, tariff: Tariff, days: int | None = None, reach: float = 0.15):
    """If use sits just above a slab limit, return (limit, units to cut, money saved)."""
    months = billing_months(days)
    for slab in reversed(tariff.slabs[:-1]):
        limit = slab.upto * months
        if limit < units <= limit * (1 + reach):
            saved = estimate_bill(units, tariff, days).total - estimate_bill(limit, tariff, days).total
            return limit, units - limit, saved
    return None
