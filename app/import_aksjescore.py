"""Copy scores from an aksjescore SQLite database into signals/scores.csv.

    python -m app.import_aksjescore path/to/aksjescore.db

aksjescore's total (0..100) becomes a score in -1..1: (total - 50) / 50. With the
default thresholds the Sentiment model then buys only at total >= 60 and exits at
total <= 25. Only instruments enabled in the universe are exported.
"""
from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

import pandas as pd


def next_open(day: str):
    """09:00 Oslo time on the next weekday: when orders decided on `day` are filled."""
    from datetime import datetime, time, timedelta
    from zoneinfo import ZoneInfo
    d = datetime.fromisoformat(day).date() + timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return datetime.combine(d, time(9, 0), ZoneInfo("Europe/Oslo"))


def known_before_open(day: str, stamp) -> bool:
    """True if something stamped `stamp` (UTC) was known before the orders of `day` were filled."""
    if not stamp:
        return True
    ts = pd.to_datetime(str(stamp), utc=True, errors="coerce")
    return True if pd.isna(ts) else ts < pd.Timestamp(next_open(str(day)[:10]))


def export_scores(db_path, universe_csv, out_csv, days: int = 30) -> int:
    uni = pd.read_csv(universe_csv, dtype={"symbol": str})
    uni = uni[uni["enabled"].astype(str).str.lower() == "true"]
    by_ticker = dict(zip(uni["yahoo_ticker"], uni["symbol"]))
    con = sqlite3.connect(f"file:{Path(db_path).resolve()}?mode=ro", uri=True)
    try:
        cols = {r[1] for r in con.execute("PRAGMA table_info(daily_scores)")}
        created = ("COALESCE(updated_at, created_at)" if {"updated_at", "created_at"} <= cols
                   else "created_at" if "created_at" in cols else "NULL")
        rows = pd.read_sql_query(
            f"SELECT ticker, score_date AS date, total, {created} AS created FROM daily_scores "
            "WHERE score_date >= date('now', ?) ORDER BY score_date, ticker",
            con, params=(f"-{int(days)} days",))
    finally:
        con.close()
    rows = rows[rows["ticker"].isin(by_ticker) & rows["total"].between(0, 100)]
    # A score written after the next open cannot have been used for that day's orders.
    rows = rows[[known_before_open(d, c) for d, c in zip(rows["date"], rows["created"])]]
    out = pd.DataFrame({
        "symbol": rows["ticker"].map(by_ticker),
        "date": rows["date"],
        "score": ((rows["total"] - 50) / 50).round(4),
    })
    Path(out_csv).parent.mkdir(parents=True, exist_ok=True)
    # Keep what was exported before: scores are a record of what was known at the time, and a
    # model added later is replayed from the start of the test.
    if Path(out_csv).exists() and Path(out_csv).stat().st_size:
        old = pd.read_csv(out_csv, dtype={"symbol": str, "date": str})
        out = pd.concat([old, out]).drop_duplicates(["symbol", "date"], keep="first")
    out = out.sort_values(["date", "symbol"])
    out.to_csv(out_csv, index=False)
    return len(out)


def saved_after_close(day: str, created_at) -> bool:
    """True if a row for `day` was written after Oslo's close that day (16:30 local time)."""
    if not created_at:
        return True                                    # older rows without a timestamp
    from datetime import datetime, time
    from zoneinfo import ZoneInfo
    oslo = ZoneInfo("Europe/Oslo")
    try:
        created = datetime.fromisoformat(str(created_at).replace("Z", "")).replace(tzinfo=ZoneInfo("UTC"))
        close = datetime.combine(datetime.fromisoformat(day).date(), time(16, 30), oslo)
    except ValueError:
        return True
    return created >= close


def compare_closes(db_path, bars: dict, tickers: dict[str, str], tolerance: float = 0.01) -> dict | None:
    """Cross-check our closes against aksjescore's for the newest date both have.

    The two projects fetch prices independently, so a disagreement points at bad data.
    Returns {"date", "compared", "mismatched": [(symbol, ours, theirs), ...]} or None.
    """
    if not Path(db_path).exists():
        return None
    con = sqlite3.connect(f"file:{Path(db_path).resolve()}?mode=ro", uri=True)
    try:
        cols = {r[1] for r in con.execute("PRAGMA table_info(daily_scores)")}
        created = "created_at" if "created_at" in cols else "NULL"
        rows = con.execute(
            f"SELECT ticker, score_date, close_price, {created} FROM daily_scores WHERE close_price > 0 "
            "AND score_date >= date('now', '-10 days')").fetchall()
    except sqlite3.Error:
        return None
    finally:
        con.close()
    by_ticker = {t: s for s, t in tickers.items()}
    theirs: dict[str, dict[str, float]] = {}
    for ticker, day, close, created in rows:
        if not saved_after_close(day, created):
            continue            # saved during the trading day: not a closing price (seen 2026-12-02)
        if ticker in by_ticker:
            theirs.setdefault(day, {})[by_ticker[ticker]] = float(close)
    days = sorted(theirs, reverse=True)
    for n, day in enumerate(days):                         # newest date that we also have
        previous = theirs[days[n + 1]] if n + 1 < len(days) else {}
        pairs = []
        for sym, close in theirs[day].items():
            if previous.get(sym) == close:
                continue        # unchanged since their previous run: no trade, or their fetch was stale
            df = bars.get(sym)
            if df is None:
                continue
            ours = [float(c) for d, c in zip(df.index, df["close"]) if d.isoformat() == day]
            if ours:
                pairs.append((sym, ours[0], close))
        if len(pairs) >= 20:
            bad = [(s, round(o, 4), round(c, 4)) for s, o, c in pairs if abs(o / c - 1) > tolerance]
            return {"date": day, "compared": len(pairs), "mismatched": sorted(bad)}
    return None


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("db")
    p.add_argument("--universe", default="config/universe.csv")
    p.add_argument("--out", default="signals/scores.csv")
    a = p.parse_args()
    n = export_scores(a.db, a.universe, a.out)
    print(f"[aksjescore] wrote {n} score rows to {a.out}")


if __name__ == "__main__":
    main()
