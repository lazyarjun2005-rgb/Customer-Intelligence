"""Formatting helpers for the dashboard (currency, percentages, numbers)."""
from __future__ import annotations


def money(value, *, compact: bool = False, decimals: int = 2) -> str:
    if value is None:
        return "—"
    if compact:
        return _compact(float(value), prefix="$")
    return f"${float(value):,.{decimals}f}"


def _compact(value: float, *, prefix: str = "") -> str:
    sign = "-" if value < 0 else ""
    v = abs(value)
    if v >= 1e9:
        return f"{sign}{prefix}{v/1e9:.2f}B"
    if v >= 1e6:
        return f"{sign}{prefix}{v/1e6:.2f}M"
    if v >= 1e3:
        return f"{sign}{prefix}{v/1e3:.1f}K"
    return f"{sign}{prefix}{v:.0f}"


def number(value, decimals: int = 0) -> str:
    if value is None:
        return "—"
    return f"{float(value):,.{decimals}f}"


def percent_fraction(value, decimals: int = 1) -> str:
    """0.3372 -> '33.7%'."""
    if value is None:
        return "—"
    return f"{float(value) * 100:.{decimals}f}%"


def percent_value(value, decimals: int = 1) -> str:
    """Value already on a 0–100 scale (e.g. retention_pct) -> '42.0%'."""
    if value is None:
        return "—"
    return f"{float(value):.{decimals}f}%"


def decimal(value, decimals: int = 3) -> str:
    """Plain decimal for scores and metrics (no suffix).

    Used for ROC-AUC, PR-AUC, balanced accuracy, Brier, etc. — these are not
    multipliers, so a trailing "x" would be wrong.
    """
    if value is None:
        return "—"
    return f"{float(value):.{decimals}f}"