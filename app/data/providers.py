"""Price data providers. Each returns daily OHLCV with a datetime.date index."""
from __future__ import annotations

from datetime import date as Date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

COLUMNS = ["open", "high", "low", "close", "volume"]
MARKET_TZ = ZoneInfo("Europe/Oslo")
BAR_FINAL_AFTER = time(18, 0)       # Oslo closes 16:25, Stockholm/Helsinki 17:30 CET; Yahoo is delayed


def last_completed_bar_date(now: datetime | None = None) -> Date:
    """Today's bar only counts once the session is over; otherwise use up to yesterday."""
    now = (now or datetime.now(MARKET_TZ)).astimezone(MARKET_TZ)
    if now.time() >= BAR_FINAL_AFTER:
        return now.date()
    return (now - pd.Timedelta(days=1)).date()


def clean(df: pd.DataFrame, cutoff: Date | None = None) -> pd.DataFrame:
    """OHLCV plus `dividends` (cash per share on the ex-date) and `splits` (ratio, 0 = none)."""
    df = df.rename(columns=lambda c: str(c).lower().replace("stock splits", "splits"))
    for extra in ("dividends", "splits"):
        if extra not in df.columns:
            df[extra] = 0.0
    df = df[COLUMNS + ["dividends", "splits"]].dropna(subset=["open", "high", "low", "close"])
    df[["dividends", "splits"]] = df[["dividends", "splits"]].fillna(0.0)
    df.index = pd.to_datetime(df.index).date
    df = df[~pd.Index(df.index).duplicated(keep="last")].sort_index()
    df = df[(df[["open", "high", "low", "close"]] > 0).all(axis=1)]
    if cutoff:
        df = df[[d <= cutoff for d in df.index]]
    return df


def total_return_view(bars: pd.DataFrame) -> pd.DataFrame:
    """Prices adjusted for dividends, anchored so the LAST bar equals the traded price.

    Signals are computed on this view so an ex-dividend drop is not mistaken for a loss
    or a broken trend. Fills always use the raw prices.
    """
    if "dividends" not in bars.columns or not (bars["dividends"] > 0).any():
        return bars
    step = 1.0 - (bars["dividends"] / bars["close"].shift(1)).fillna(0.0).clip(upper=0.9)
    factor = step[::-1].cumprod()[::-1].shift(-1).fillna(1.0)   # product of later ex-dates
    out = bars.copy()
    for col in ("open", "high", "low", "close"):
        out[col] = bars[col] * factor
    return out


class CsvProvider:
    """One file per symbol: <dir>/<SYMBOL>.csv with date,open,high,low,close,volume."""

    def __init__(self, directory):
        self.dir = Path(directory)

    def history(self, tickers: dict[str, str], cutoff: Date | None = None) -> dict[str, pd.DataFrame]:
        out = {}
        for symbol in tickers:
            path = self.dir / f"{symbol}.csv"
            if path.exists():
                out[symbol] = clean(pd.read_csv(path, index_col="date"), cutoff)
        return out

    def fx(self, currencies, base="NOK") -> dict[str, float]:
        path = self.dir / "fx.csv"          # currency,rate
        rates = {base: 1.0}
        if path.exists():
            rates.update(pd.read_csv(path).set_index("currency")["rate"].to_dict())
        return rates


YAHOO_HOSTS = ["https://query1.finance.yahoo.com", "https://query2.finance.yahoo.com"]
YAHOO_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; FinanceBot/1.0)", "Accept": "application/json"}
RETRY_STATUS = {429, 500, 502, 503, 504}


def parse_chart(payload: dict, closes_only: bool = False, now_ts: float | None = None) -> pd.DataFrame:
    """Turn one Yahoo chart response into our bar format.

    Yahoo leaves the close of the newest daily bar empty for many hours after the session
    and reports the closing price as `regularMarketPrice` instead. That price is used for
    the newest bar when it belongs to the same day and the regular session has ended
    (meta.currentTradingPeriod.regular.end). Any other bar without a close is dropped.
    With closes_only (indices, FX) the other price fields may be missing or zero.
    """
    import time as _time
    result = payload["chart"]["result"][0]
    stamps = result.get("timestamp") or []
    meta = result.get("meta") or {}
    offset = int(meta.get("gmtoffset") or 0)
    quote = {k: list(v) if v else v for k, v in result["indicators"]["quote"][0].items()}
    closes = quote.get("close") or []
    last_price, last_time = meta.get("regularMarketPrice"), meta.get("regularMarketTime")
    # The session must be over. (Checking the age of the last price is not enough: Yahoo's
    # Nordic prices are delayed 15 minutes, so a mid-session price always looks old.)
    session_end = ((meta.get("currentTradingPeriod") or {}).get("regular") or {}).get("end")
    if session_end and stamps:
        # currentTradingPeriod describes today's (or the next) session, which may be a later
        # day than the newest bar. Move its closing time onto the newest bar's own day.
        bar_day = (int(stamps[-1]) + offset) // 86400
        session_end = bar_day * 86400 + (int(session_end) + offset) % 86400 - offset
    if (stamps and closes and closes[-1] is None and last_price and last_time and session_end
            and (int(last_time) + offset) // 86400 == (int(stamps[-1]) + offset) // 86400
            and (now_ts or _time.time()) >= int(session_end) + 5 * 60):
        closes[-1] = float(last_price)
        for key, pick in (("high", max), ("low", min)):
            series = quote.get(key)
            if series and series[-1]:
                series[-1] = pick(series[-1], closes[-1])

    def day(ts) -> Date:
        return datetime.fromtimestamp(int(ts) + offset, tz=ZoneInfo("UTC")).date()

    events = result.get("events") or {}
    divs = {day(e["date"]): float(e["amount"]) for e in (events.get("dividends") or {}).values()
            if e.get("amount")}
    splits = {day(e["date"]): float(e["numerator"]) / float(e["denominator"])
              for e in (events.get("splits") or {}).values()
              if e.get("numerator") and e.get("denominator")}
    def attach(events_by_day: dict, days: list, merge) -> dict:
        """Move an event whose own day has no usable bar to the next day that has one."""
        out: dict = {}
        for d0, value in sorted(events_by_day.items()):
            nxt = next((d for d in days if d >= d0), None)
            if nxt is not None and days[0] <= d0:
                out[nxt] = merge(out[nxt], value) if nxt in out else value
        return out

    rows, index = [], []
    cols = [quote.get(k) or [None] * len(stamps) for k in ("open", "high", "low", "close", "volume")]
    for ts, o, h, l, c, v in zip(stamps, *cols):
        if c is None or c <= 0:
            continue
        if closes_only:
            o, h, l = (x if x else c for x in (o, h, l))
        elif None in (o, h, l) or min(o, h, l) <= 0:
            continue
        d = day(ts)
        index.append(d)
        rows.append({"open": float(o), "high": float(h), "low": float(l), "close": float(c),
                     "volume": float(v or 0), "dividends": 0.0, "splits": 0.0})
    if index:
        days = sorted(set(index))
        divs, splits = attach(divs, days, lambda a, b: a + b), attach(splits, days, lambda a, b: a * b)
        for d, row in zip(index, rows):
            row["dividends"], row["splits"] = divs.get(d, 0.0), splits.get(d, 0.0)
    df = pd.DataFrame(rows, index=index, columns=COLUMNS + ["dividends", "splits"])
    return df[~pd.Index(df.index).duplicated(keep="last")].sort_index()


class YahooProvider:
    """Free delayed daily data straight from Yahoo's chart endpoint. Play money only.

    (The yfinance library was dropped: version 1.8 returned the newest bar without a close.)
    """

    def __init__(self, period: str = "2y", workers: int = 4):
        self.period, self.workers = period, workers

    def _get(self, ticker: str) -> dict | None:
        import json, time, urllib.error, urllib.parse, urllib.request
        params = {"interval": "1d", "events": "div,splits"}
        if self.period[:4].isdigit():
            # An explicit start date. (range=max returns roughly one bar a month, not daily bars.)
            start = datetime.fromisoformat(self.period).replace(tzinfo=ZoneInfo("UTC"))
            params.update(period1=int(start.timestamp()), period2=int(time.time()) + 86400)
        else:
            params["range"] = self.period
        query = urllib.parse.urlencode(params)
        for host in YAHOO_HOSTS:
            url = f"{host}/v8/finance/chart/{urllib.parse.quote(ticker)}?{query}"
            for attempt in range(1, 4):
                try:
                    req = urllib.request.Request(url, headers=YAHOO_HEADERS)
                    with urllib.request.urlopen(req, timeout=20) as resp:
                        return json.loads(resp.read().decode("utf-8"))
                except urllib.error.HTTPError as exc:
                    if exc.code == 404:
                        return None
                    if exc.code not in RETRY_STATUS:
                        break
                except (urllib.error.URLError, TimeoutError, ValueError):
                    pass
                time.sleep(2 ** attempt)
        return None

    def _one(self, ticker: str, cutoff, closes_only: bool) -> pd.DataFrame | None:
        payload = self._get(ticker)
        if payload is None:
            return None
        try:
            df = parse_chart(payload, closes_only)
        except (KeyError, IndexError, TypeError, ValueError):
            return None
        if cutoff:
            df = df[[d <= cutoff for d in df.index]]
        return df if len(df) else None

    def history(self, tickers: dict[str, str], cutoff: Date | None = None,
                closes_only: bool = False) -> dict[str, pd.DataFrame]:
        from concurrent.futures import ThreadPoolExecutor
        out: dict[str, pd.DataFrame] = {}
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            for symbol, df in zip(tickers, pool.map(lambda t: self._one(t, cutoff, closes_only),
                                                     tickers.values())):
                if df is not None:
                    out[symbol] = df
        missing = [s for s in tickers if s not in out]
        if missing:
            print(f"[data] no bars for {len(missing)}: {', '.join(missing[:25])}"
                  + (" ..." if len(missing) > 25 else ""))
        return out

    def fx(self, currencies, base="NOK") -> dict[str, float]:
        rates = {base: 1.0}
        for ccy in sorted(set(currencies) - {base}):
            df = self._one(f"{ccy}{base}=X", None, True)
            if df is not None and float(df["close"].iloc[-1]) > 0:
                rates[ccy] = float(df["close"].iloc[-1])
            else:
                print(f"[fx] no rate for {ccy}{base}; shares in {ccy} are skipped this run")
        return rates


def liquid_symbols(bars: dict[str, pd.DataFrame], fx_by_symbol: dict[str, float],
                   min_turnover: float = 1e6, min_price: float = 1.0, window: int = 60,
                   min_bars: int = 60, max_daily_move: float = 0.5, move_window: int = 252) -> set[str]:
    """Symbols whose median daily turnover (base currency) is high enough to trade.

    Uses only the bars passed in, so it is as point-in-time as the data itself.
    """
    ok = set()
    for sym, df in bars.items():
        if len(df) < min_bars:
            continue
        # A one-day move beyond +/-50 % is almost always a corporate action (capital
        # distribution, unadjusted split) or a bad tick; price-based signals are meaningless.
        jumps = df["close"].tail(move_window + 1).pct_change().abs()
        if float(jumps.max()) > max_daily_move:
            continue
        tail = df.tail(window)
        turnover = float((tail["close"] * tail["volume"]).median()) * fx_by_symbol.get(sym, 1.0)
        if turnover >= min_turnover and float(tail["close"].iloc[-1]) >= min_price:
            ok.add(sym)
    return ok


def drop_incomplete_day(bars: dict[str, pd.DataFrame], currency: dict[str, str], symbols: set[str],
                        today: Date, min_share: float = 0.8) -> tuple[dict[str, pd.DataFrame], str]:
    """Postpone today's bars if any home market is missing many of them.

    A day is booked once and never redone, so booking it on half the prices would skip stops
    and signals for good. Later runs the same evening try again; from the next day on the
    data is accepted as it is (a market may have been closed for a holiday).
    Returns (bars, reason); reason is "" when nothing was dropped.
    """
    newest = max((df.index[-1] for df in bars.values()), default=None)
    if newest is None or newest < today:
        return bars, ""
    short = []
    for ccy in sorted({currency[s] for s in symbols if s in bars}):
        mine = [s for s in symbols if s in bars and currency[s] == ccy]
        have = sum(bars[s].index[-1] == newest for s in mine)
        if len(mine) >= 5 and have < min_share * len(mine):
            short.append(f"{ccy} {have}/{len(mine)}")
    if not short:
        return bars, ""
    cut = {s: (df.iloc[:-1] if df.index[-1] == newest else df) for s, df in bars.items()}
    return {s: df for s, df in cut.items() if len(df)}, f"{newest}: only " + ", ".join(short) + " have a price"


def equal_weight_index(bars: dict[str, pd.DataFrame], symbols) -> pd.Series | None:
    """A simple market index built from our own shares: average daily return, compounded."""
    closes = pd.DataFrame({s: total_return_view(bars[s])["close"] for s in symbols if s in bars})
    if closes.shape[1] < 5:
        return None
    daily = closes.pct_change(fill_method=None).clip(-0.5, 0.5).mean(axis=1, skipna=True).fillna(0.0)
    return 100.0 * (1.0 + daily).cumprod()
