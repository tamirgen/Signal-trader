"""Risk limits for the active (aggressive) portfolio. Pure functions: no network, easy to test.

Aggressive does not mean unbounded. These limits exist so that a bug, a bad ticket or a manipulated input cannot do
unlimited damage, even on paper, and so the contest result means something. The ceilings below are constants in code:
rules.yaml may tighten them but can never loosen them; loosening needs a reviewed code change.

An order that REDUCES exposure (sells a long, covers a short) is always allowed, even when trading is halted.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# Hard ceilings (the owner approved these on 2026-11-30).
CEILING = {"max_gross_x": 2.0, "max_position_pct": 0.20, "max_net_short_pct": 0.50,
           "halt_daily_loss_pct": 0.05, "halt_drawdown_pct": 0.15, "min_price": 5.0, "max_orders_per_run": 12, "max_positions": 20,
           "max_sector_pct": 0.60}
NEVER_TRADE = frozenset({"SPY", "VOO", "IVV", "SPLG"})                       # the benchmark funds
MAJOR_EXCHANGES = frozenset({"NYSE", "NASDAQ", "ARCA", "AMEX", "BATS"})
SYMBOL_RE = re.compile(r"^[A-Z]{1,5}(\.[A-Z]{1,2})?$")
LEVERAGED_NAME = re.compile(r"\b(2X|3X|-1X|-2X|-3X|ULTRA|ULTRAPRO|ULTRASHORT|BULL|BEAR|INVERSE|LEVERAGED)\b", re.I)


@dataclass(frozen=True)
class Limits:
    max_gross_x: float = 2.0
    max_position_pct: float = 0.20
    max_net_short_pct: float = 0.50
    halt_daily_loss_pct: float = 0.05
    halt_drawdown_pct: float = 0.15
    min_price: float = 5.0
    max_orders_per_run: int = 12
    max_positions: int = 20
    max_sector_pct: float = 0.60


def limits_from_rules(rules: dict | None) -> Limits:
    """Limits from rules.yaml, never looser than the ceilings. The halt thresholds count as 'looser' when larger."""
    r = (rules or {}).get("risk") or {}
    vals = {}
    for key, ceiling in CEILING.items():
        wanted = r.get(key, ceiling)
        if key == "min_price":                      # a higher minimum price is the tighter setting
            vals[key] = max(float(wanted), ceiling)
        elif key in ("max_orders_per_run", "max_positions"):
            vals[key] = min(int(wanted), int(ceiling))
        else:
            vals[key] = min(float(wanted), float(ceiling))
    return Limits(**vals)


def load_sectors(path=None) -> dict[str, str]:
    """symbol -> sector, from sectors.yaml (empty if the file is missing, which switches the sector check off)."""
    import yaml
    from pathlib import Path
    p = Path(path) if path else Path(__file__).resolve().parent / "sectors.yaml"
    try:
        raw = yaml.safe_load(p.read_text()) or {}
    except FileNotFoundError:
        return {}
    return {sym: sector for sector, syms in raw.items() for sym in syms or []}


def sector_exposure(positions: dict[str, float], sectors: dict[str, str]) -> dict[str, float]:
    out: dict[str, float] = {}
    for sym, v in positions.items():
        if v > 0:
            out[sectors.get(sym, "Unknown")] = out.get(sectors.get(sym, "Unknown"), 0.0) + v
    return out


def sector_problem(symbol: str, side: str, value: float, equity: float, positions: dict[str, float], sectors: dict[str, str],
                   limits: "Limits") -> str | None:
    """Backstop only (60%): a buy may not take one sector above max_sector_pct of equity. The 30% diversification target is a guideline in the briefing, not a rule. Sells are always allowed. No sector file: no check."""
    if side != "buy" or not sectors:
        return None
    sector = sectors.get(symbol)
    if sector is None:
        return f"{symbol} has no sector on file; add it to sectors.yaml first"
    after = sector_exposure(positions, sectors).get(sector, 0.0) + value
    if after > limits.max_sector_pct * equity:
        return (f"{sector} would be ${after:,.0f}, above {limits.max_sector_pct:.0%} of equity "
                f"(${limits.max_sector_pct * equity:,.0f}); diversify or sell something in {sector} first")
    return None


def gross(positions: dict[str, float]) -> float:
    return sum(abs(v) for v in positions.values())


def net_short(positions: dict[str, float]) -> float:
    return sum(-v for v in positions.values() if v < 0)


def net_exposure(positions: dict[str, float], equity: float) -> float:
    """Net market exposure as a fraction of equity (longs minus shorts)."""
    return sum(positions.values()) / equity if equity else 0.0


def halted_reason(equity: float, day_start_equity: float | None, peak_equity: float | None, limits: Limits) -> str | None:
    """Why NEW risk is not allowed right now, or None. Reductions are still allowed."""
    if day_start_equity and equity / day_start_equity - 1 <= -limits.halt_daily_loss_pct:
        return f"down {equity / day_start_equity - 1:.1%} today (limit -{limits.halt_daily_loss_pct:.0%})"
    if peak_equity and equity / peak_equity - 1 <= -limits.halt_drawdown_pct:
        return f"down {equity / peak_equity - 1:.1%} from the peak (limit -{limits.halt_drawdown_pct:.0%})"
    return None


def asset_problem(symbol: str, asset: dict | None, side: str) -> str | None:
    """Why this instrument is not allowed (unknown asset data is a problem too)."""
    if not isinstance(symbol, str) or not SYMBOL_RE.match(symbol):
        return f"invalid symbol {symbol!r}"
    if symbol in NEVER_TRADE:
        return f"{symbol} is a benchmark fund and is never traded"
    if asset is None:
        return "no asset information"
    if asset.get("asset_class", "us_equity") not in ("us_equity",):
        return f"asset class {asset.get('asset_class')} is not allowed (US stocks and ETFs only)"
    if not asset.get("tradable", False) or asset.get("status", "active") != "active":
        return "not tradable"
    if asset.get("exchange") not in MAJOR_EXCHANGES:
        return f"exchange {asset.get('exchange')} is not a major exchange"
    if LEVERAGED_NAME.search(asset.get("name") or ""):
        return "leveraged or inverse fund (it would make the exposure limit meaningless)"
    if side == "short" and not (asset.get("shortable") and asset.get("easy_to_borrow")):
        return "cannot be shorted (not shortable or hard to borrow)"
    return None


def check_order(symbol: str, side: str, value: float, equity: float, positions: dict[str, float], limits: Limits,
                price: float, asset: dict | None, halt: str | None = None) -> str | None:
    """None if the order may be sent, else the reason it may not.

    side: 'buy' or 'sell'. value: positive dollars of the order. positions: signed market value per symbol
    (long positive, short negative). Selling more than a long you hold, or buying more than a short you hold,
    counts as opening a new position on the other side.
    """
    if side not in ("buy", "sell"):
        return f"invalid side {side!r}"
    if not (value > 0) or equity <= 0:
        return "order value and equity must be positive"
    if not isinstance(symbol, str) or not SYMBOL_RE.match(symbol):
        return f"invalid symbol {symbol!r}"
    current = positions.get(symbol, 0.0)
    after = current + (value if side == "buy" else -value)
    if abs(after) <= abs(current) + 1e-9:                 # reduces (or keeps) exposure in this symbol
        if symbol in NEVER_TRADE and current == 0:
            return f"{symbol} is a benchmark fund and is never traded"
        return None
    # From here the order adds exposure.
    opening_side = "short" if after < 0 else "long"
    problem = asset_problem(symbol, asset, opening_side)
    if problem:
        return problem
    if halt:
        return f"trading new risk is halted: {halt}"
    if price < limits.min_price:
        return f"price ${price:,.2f} is below the ${limits.min_price:,.0f} minimum (no penny stocks)"
    if current == 0 and sum(1 for v in positions.values() if abs(v) > 1e-9) >= limits.max_positions:
        return f"already {limits.max_positions} open positions, the maximum; sell one first"
    if abs(after) > limits.max_position_pct * equity:
        return (f"position would be ${abs(after):,.0f}, above {limits.max_position_pct:.0%} of equity "
                f"(${limits.max_position_pct * equity:,.0f})")
    new = dict(positions)
    new[symbol] = after
    if gross(new) > limits.max_gross_x * equity:
        return f"total exposure would be ${gross(new):,.0f}, above {limits.max_gross_x:.1f}x equity (${limits.max_gross_x * equity:,.0f})"
    if net_short(new) > limits.max_net_short_pct * equity:
        return f"short exposure would be ${net_short(new):,.0f}, above {limits.max_net_short_pct:.0%} of equity"
    return None
