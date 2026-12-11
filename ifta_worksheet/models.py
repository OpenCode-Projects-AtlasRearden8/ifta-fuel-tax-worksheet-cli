"""Data structures shared by the loader, calculator, and report writer."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class WorksheetRow:
    """One jurisdiction's reported miles and fuel purchases for the quarter."""

    jurisdiction: str
    miles: float
    gallons: float


@dataclass(frozen=True)
class JurisdictionResult:
    """Calculated IFTA figures for a single jurisdiction."""

    jurisdiction: str
    miles: float
    purchased_gallons: float
    taxable_gallons: float
    net_gallons: float
    rate: float
    tax_due: float
    receipt_gallons: float | None
    receipt_gap: float | None
    flags: tuple[str, ...] = ()


@dataclass
class WorksheetResult:
    """The full worksheet calculation plus validation messages."""

    quarter: str
    rows: list[JurisdictionResult]
    total_miles: float
    total_purchased_gallons: float
    fleet_mpg: float
    total_tax_due: float
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    @property
    def total_taxable_gallons(self) -> float:
        value = round(sum(row.taxable_gallons for row in self.rows), 6)
        return 0.0 if value == 0 else value

    @property
    def total_net_gallons(self) -> float:
        value = round(sum(row.net_gallons for row in self.rows), 6)
        return 0.0 if value == 0 else value
