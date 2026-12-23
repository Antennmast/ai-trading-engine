"""Logic flaws found in the code review of 2026-12-23. Each test failed before the fix."""
import sqlite3
from datetime import date, timedelta

import pandas as pd
import pytest

from app.engine import Instrument, run_engine
from app.portfolio import PendingOrder, Portfolio, Position
from app.risk import RiskLimits
from app.sim_broker import Costs, SimBroker
from app.strategy import (BuyAndHold, MomentumRotation, MomentumWithBrake, ScoreBook,
                          ScoreRotation)
from conftest import make_bars

FREE = Costs(commission_rate=0, min_commission=0, slippage_bps=0, min_order_value=0)


def go(pf, bars, strategy, ccy=None, **kw):
    ins = {s: Instrument(s, (ccy or {}).get(s, "NOK")) for s in bars}
    fx = {"NOK": 1.0, "DKK": 1.0}
    return run_engine(pf, bars, ins, fx, RiskLimits(), SimBroker(pf, kw.pop("costs", FREE)), strategy,
                      use_halt=False, **kw)


def test_monthly_rebalance_waits_until_all_markets_are_open():
    """1 May: Oslo closed, Copenhagen open. Only Danish shares had bars and filled the portfolio."""
    bars, ccy = {}, {}
    for i in range(8):
        bars[f"NO{i}"] = make_bars([100 * (1.004 + i / 1e4) ** k for k in range(400)], start=date(2024, 1, 1))
        bars[f"DK{i}"] = make_bars([100 * (1.0001 + i / 1e5) ** k for k in range(400)], start=date(2024, 1, 1))
        ccy[f"NO{i}"], ccy[f"DK{i}"] = "NOK", "DKK"
    holiday = date(2025, 5, 1)
    for i in range(8):
        bars[f"NO{i}"] = bars[f"NO{i}"].drop(index=holiday)
    pf = Portfolio(cash=100_000)
    pf.last_date = "2025-04-30"
    cut = {s: df[[d <= holiday for d in df.index]] for s, df in bars.items()}
    go(pf, cut, MomentumRotation(top_n=5), ccy)
    assert not pf.pending                               # no decision on a half-closed day
    cut = {s: df[[d <= date(2025, 5, 2) for d in df.index]] for s, df in bars.items()}
    go(pf, cut, MomentumRotation(top_n=5), ccy)
    assert {o.symbol[:2] for o in pf.pending} == {"NO"}


def test_braked_portfolio_does_not_reenter_mid_month():
    bars = {f"S{i}": make_bars([100 * 1.002 ** k for k in range(300)], start=date(2024, 3, 1)) for i in range(3)}
    days = list(bars["S0"].index)
    k = next(i for i in range(280, 300) if days[i].month == days[i - 1].month)   # not a new month
    idx = pd.Series([100.0] * k + [130.0] * (300 - k), index=days)               # index jumps above average
    pf = Portfolio(cash=100_000)
    pf.last_date = days[k - 1].isoformat()
    cut = {s: df.iloc[: k + 1] for s, df in bars.items()}
    go(pf, cut, MomentumWithBrake(top_n=3), market=idx)
    assert not pf.pending


def test_score_rotation_retries_when_scores_are_missing_on_the_first_day():
    bars = {f"S{i}": make_bars([100.0] * 60, start=date(2025, 1, 1)) for i in range(3)}
    pf = Portfolio(cash=10_000)
    pf.positions["S0"] = Position("S0", 10, 100, "NOK", 0, "2025-01-10")
    pf.last_date = "2025-01-31"
    late = ScoreBook(pd.DataFrame([{"symbol": s, "date": "2025-02-04", "score": v}
                                   for s, v in (("S0", 0.1), ("S1", 0.9), ("S2", 0.8))]))
    for d in (date(2025, 2, 3), date(2025, 2, 4)):
        go(pf, {s: df[[x <= d for x in df.index]] for s, df in bars.items()}, ScoreRotation(top_n=2), scores=late)
    assert {(o.side, o.symbol) for o in pf.pending} == {("SELL", "S0"), ("BUY", "S1"), ("BUY", "S2")}


def test_split_during_catch_up_does_not_trigger_stop():
    """Yahoo's prices are already adjusted for a split on the second of two missed days."""
    df = make_bars([50.0] * 5, start=date(2025, 1, 6))
    df["dividends"], df["splits"] = 0.0, 0.0
    df.iloc[3, df.columns.get_loc("splits")] = 2.0
    pf = Portfolio(cash=0)
    pf.positions["A"] = Position("A", 10, 100, "NOK", 90, "2025-01-06")
    pf.last_date, pf.last_prices, pf.last_price_dates = "2025-01-07", {"A": 100.0}, {"A": "2025-01-07"}
    rows = go(pf, {"A": df}, BuyAndHold())
    assert pf.positions["A"].qty == 20 and [r["equity"] for r in rows] == [1000.0] * 3


def test_dividend_on_a_bar_that_arrived_late_is_still_paid():
    a, b = make_bars([100.0] * 4, start=date(2025, 1, 6)), make_bars([50.0] * 4, start=date(2025, 1, 6))
    for df in (a, b):
        df["dividends"], df["splits"] = 0.0, 0.0
    a.iloc[2, a.columns.get_loc("dividends")] = 5.0
    pf = Portfolio(cash=0)
    pf.positions["A"] = Position("A", 10, 100, "NOK", 0, "2025-01-06")
    pf.last_date, pf.last_price_dates = "2025-01-07", {"A": "2025-01-07"}
    hold = MomentumRotation()
    go(pf, {"A": a.iloc[:2], "B": b.iloc[:3]}, hold)     # 8 Jan booked while A's bar was missing
    go(pf, {"A": a, "B": b}, hold)                       # 9 Jan: the 8 Jan bar has turned up
    assert pf.cash == pytest.approx(50.0)


def test_sell_orders_do_not_expire():
    a, b = make_bars([100.0] * 12, start=date(2025, 1, 6)), make_bars([50.0] * 12, start=date(2025, 1, 6))
    pf = Portfolio(cash=0)
    pf.positions["A"] = Position("A", 10, 100, "NOK", 0, "2025-01-06")
    pf.pending = [PendingOrder("A", "SELL", 10, "2025-01-07")]
    pf.last_date, pf.last_price_dates = "2025-01-07", {"A": "2025-01-07"}
    gap = a.drop(index=list(a.index[2:8]))               # suspended for six sessions
    go(pf, {"A": gap, "B": b}, MomentumRotation())
    assert "A" not in pf.positions


def test_tiny_leftover_buy_is_skipped():
    pf = Portfolio(cash=900)
    br = SimBroker(pf, Costs())
    assert br.buy("A", 97, 100.0, "NOK", 1.0, 0, "2025-01-02") == 0 and pf.cash == 900


def test_llm_does_not_see_headlines_from_after_the_open(tmp_path):
    from app.llm_agent import recent_headlines
    db = tmp_path / "n.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE seen_messages (ticker, title, published, seen_at)")
    con.executemany("INSERT INTO seen_messages VALUES (?,?,?,?)", [
        ("A.OL", "before open", "2026-12-15T07:30:00.000Z", "2026-12-15 13:00:00"),
        ("A.OL", "after open", "2026-12-15T10:30:00.000Z", "2026-12-15 13:00:00")])
    con.commit(); con.close()
    assert recent_headlines(db, {"A": "A.OL"}, date(2026, 12, 14)) == {"A": ["before open"]}


def test_scores_written_after_the_open_are_not_used_and_old_ones_are_kept(tmp_path):
    from app.import_aksjescore import export_scores
    d = date.today() - timedelta(days=7)
    while d.weekday() > 2:
        d -= timedelta(days=1)
    nxt = d + timedelta(days=1)
    db, uni, out = tmp_path / "s.db", tmp_path / "u.csv", tmp_path / "o.csv"
    uni.write_text("symbol,enabled,yahoo_ticker\nA,true,A.OL\nB,true,B.OL\n")
    out.write_text(f"symbol,date,score\nA,2025-01-02,0.5\nB,{d},0.3\n")
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE daily_scores (ticker, score_date, total, created_at)")
    con.executemany("INSERT INTO daily_scores VALUES (?,?,?,?)", [
        ("A.OL", str(d), 90, f"{nxt} 12:00:00"), ("B.OL", str(d), 90, f"{d} 20:00:00")])
    con.commit(); con.close()
    export_scores(db, uni, out)
    got = pd.read_csv(out)
    assert got.values.tolist() == [["A", "2025-01-02", 0.5], ["B", str(d), 0.3]]


def test_append_csv_refuses_a_changed_layout(tmp_path):
    """The bug of 2026-12-17: an extra column was written into equity.csv."""
    from app.report import append_csv
    f = tmp_path / "e.csv"
    append_csv(f, [{"date": "1", "equity": 2}])
    with pytest.raises(ValueError):
        append_csv(f, [{"date": "2", "equity": 3, "deposit": 0}])


def test_day_with_an_incomplete_market_is_postponed():
    from app.data.providers import drop_incomplete_day
    bars = {f"S{i}": make_bars([10.0] * 5, start=date(2025, 1, 6)) for i in range(10)}
    for i in range(6):
        bars[f"S{i}"] = bars[f"S{i}"].iloc[:4]           # Friday's bar missing for 6 of 10
    ccy, last = {s: "NOK" for s in bars}, date(2025, 1, 10)
    cut, why = drop_incomplete_day(bars, ccy, set(bars), today=last)
    assert max(df.index[-1] for df in cut.values()) == date(2025, 1, 9) and "NOK" in why
    same, why = drop_incomplete_day(bars, ccy, set(bars), today=date(2025, 1, 11))
    assert max(df.index[-1] for df in same.values()) == last and why == ""      # next day: accept


def test_equal_slots_invests_like_momentum_and_keeps_the_rules():
    from app.strategy import EqualSlots, TrendStrategy
    bars = {f"S{i:02d}": make_bars([100 * (1.003 + i / 1e4) ** k for k in range(120)]) for i in range(14)}
    day = list(bars["S00"].index)[-6]
    small, full = Portfolio(cash=100_000), Portfolio(cash=100_000)
    go(small, bars, TrendStrategy(), start=day, costs=Costs())
    rows = go(full, bars, EqualSlots(TrendStrategy()), start=day, costs=Costs())
    assert len(full.positions) == 10 and rows[-1]["positions_value"] / rows[-1]["equity"] > 0.9
    assert all(p.stop > 0 for p in full.positions.values())           # stops still in force
    assert len(small.positions) <= 5


def test_return_at_equal_risk_scales_with_volatility():
    from app.report import risk_adjust
    moves = [0.01, -0.005, 0.012, -0.004] * 8
    def curve(k):
        v, out = 100.0, [["d", 100.0], ["d", 100.0]]
        for m in moves:
            v *= 1 + k * m
            out.append(["d", v])
        return {"curve": out, "return_pct": (v / 100 - 1) * 100}
    ref, quarter = curve(1), curve(0.25)
    assert risk_adjust(quarter, ref)["return_same_risk_pct"] == pytest.approx(ref["return_pct"], rel=0.06)
