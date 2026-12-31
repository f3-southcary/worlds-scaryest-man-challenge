"""Rule types for automatically calculated achievements.

A Catalog row with Source = Auto has a `rule_type` and `rule_params` ("key=value; key=value").
Each rule type turns the attendance data into OCCURRENCES: (pax, date, key) rows meaning
"this pax qualified on this date, at the workout identified by `key`".  The scorer then decides
which occurrences actually count (one per achievement, max 2 achievements per workout).

Attendance data is a pandas DataFrame with one row per pax per event and columns:
    pax, date (datetime.date), event_id (str), q (0/1), ao (str, may be ""), key (str)
plus helper columns added by `prepare()` in score.py: n_pax (people at that event).
"""
import datetime as dt

import pandas as pd

RULE_TYPES = {
    "event": "Qualifying workouts. Filters: ao, aos, ao_contains, not_ao, role, min_pax, max_pax, "
             "min_day_pax, dates, weekday, n (default 1 = first qualifying workout; 3 = third one)",
    "month_112": "A 1-12 (posts>=12 AND q>=1) in every calendar month of the window. Params: posts, q",
    "n_in_day": "n workouts in a single day. Params: n, role, ao/aos (optional)",
    "week_pack": "n workouts in one Monday-Sunday week (two on one day count twice); lands on the last workout of that week. Params: n, role, ao/aos (optional)",
    "distinct_ao": "n different AOs within `days` days. Params: n, days, role",
    "month_goal": "A 1-12 style month goal: posts and q inside one calendar month, optionally finished by a day of the month. "
                  "Params: posts (12), q (1), by_day (default: whole month; 12 = finished before the 13th), "
                  "n_months (default 1: how many different months must qualify), role/ao filters optional",
    "networker": "Post with n or more different OTHER pax within one period (every pax who was at any workout you attended). "
                 "Params: n (default 25), period=week|month (Mon-Sun week or calendar month), role, ao/aos (optional), "
                 "land=cross (the workout where you reach n; default) or land=last (your last workout of the period)",
}

WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def _mask(series, fn):
    """Boolean mask that is safe on an empty frame."""
    return pd.Series([bool(fn(x)) for x in series], index=series.index, dtype=bool)


def _split(v):
    return [x.strip().lower() for x in str(v).replace(",", "|").split("|") if x.strip()]


def _role_filter(df, role):
    role = (role or "any").strip().lower()
    if role in ("attend", "post-only", "attend-only"):
        return df[df["q"] == 0]
    if role in ("q", "qd", "lead"):
        return df[df["q"] == 1]
    return df


def _ao_filter(df, p):
    if "ao" in p or "aos" in p:
        names = _split(p.get("ao", "")) + _split(p.get("aos", ""))
        df = df[df["ao_l"].isin(names)]
    if "ao_contains" in p:
        subs = _split(p["ao_contains"])
        df = df[_mask(df["ao_l"], lambda a: any(s in a for s in subs))]
    if "not_ao" in p:
        df = df[~df["ao_l"].isin(_split(p["not_ao"]))]
    return df


def _filter_events(att, p):
    df = _role_filter(att, p.get("role"))
    df = _ao_filter(df, p)
    if "min_pax" in p:
        df = df[df["n_pax"] >= int(p["min_pax"])]
    if "max_pax" in p:
        df = df[df["n_pax"] <= int(p["max_pax"])]
    if "min_day_pax" in p:
        # people posting across ALL events that day (excluding not_ao AOs)
        base = att
        if "not_ao" in p:
            base = base[~base["ao_l"].isin(_split(p["not_ao"]))]
        day_pax = base.groupby("date")["pax"].nunique()
        thr = int(p["min_day_pax"])
        ok = day_pax[day_pax > thr]          # "greater than N" => strictly more than N people
        df = df[df["date"].isin(ok.index)]
    if "dates" in p:
        want = {dt.date.fromisoformat(x) for x in str(p["dates"]).replace(",", "|").split("|") if x.strip()}
        df = df[df["date"].isin(want)]
    if "weekday" in p:
        wd = {WEEKDAYS.index(x[:3]) for x in _split(p["weekday"])}
        df = df[_mask(df["date"], lambda d: d.weekday() in wd)]
    return df


def _occ(rows):
    return [(r.pax, r.date, r.key) for r in rows.itertuples()]


def rule_event(att, p, start, end):
    df = _filter_events(att, p).sort_values(["date", "event_id"])
    n = max(1, int(p.get("n", 1)))
    out = []
    for pax, g in df.groupby("pax"):
        out += _occ(g.iloc[n - 1:])          # nth and later: all are valid completing workouts
    return out


def rule_n_in_day(att, p, start, end):
    df = _role_filter(att, p.get("role", "q"))
    df = _ao_filter(df, p).sort_values(["date", "event_id"])
    n = int(p.get("n", 4))
    out = []
    for (pax, d), g in df.groupby(["pax", "date"]):
        if len(g) >= n:
            out += _occ(g.iloc[n - 1:n])
    return out


def rule_week_pack(att, p, start, end):
    """n workouts (posting or Qing) in one Monday-Sunday week. Every workout counts, so two workouts
    on the same day are two chances. The achievement lands on the pax's LAST qualifying workout of
    that week, which is where it competes for the 2-per-workout limit (and where Pick my 2 shows it)."""
    df = _role_filter(att, p.get("role", "any"))
    df = _ao_filter(df, p).sort_values(["date", "event_id"])
    n = int(p.get("n", 6))
    out = []
    for pax, g in df.groupby("pax"):
        weeks = {}
        for r in g.itertuples():
            weeks.setdefault(r.date - dt.timedelta(days=r.date.weekday()), []).append(r)
        for rows in weeks.values():
            if len(rows) >= n:
                last = rows[-1]
                out.append((pax, last.date, last.key))
    return out


def rule_distinct_ao(att, p, start, end):
    df = _role_filter(att, p.get("role", "any"))
    df = df[df["ao_l"] != ""].sort_values(["date", "event_id"])
    n, days = int(p.get("n", 3)), int(p.get("days", 7))
    out = []
    for pax, g in df.groupby("pax"):
        recs = list(g.itertuples())
        for i, r in enumerate(recs):
            win = [x for x in recs[: i + 1] if (r.date - x.date).days < days]
            if len({x.ao_l for x in win}) >= n:
                out.append((pax, r.date, r.key))
    return out


def rule_month_112(att, p, start, end):
    posts_goal, q_goal = int(p.get("posts", 12)), int(p.get("q", 1))
    months, cur = [], dt.date(start.year, start.month, 1)
    while cur <= end:
        months.append((cur.year, cur.month))
        cur = dt.date(cur.year + (cur.month == 12), cur.month % 12 + 1, 1)
    out = []
    df = att.sort_values(["date", "event_id"])
    for pax, g in df.groupby("pax"):
        hit_dates, last_key = [], None
        for (y, m) in months:
            gm = g[_mask(g["date"], lambda d: (d.year, d.month) == (y, m))]
            posts = qs = 0
            hit = None
            for r in gm.itertuples():
                posts += 1
                qs += int(r.q)
                if posts >= posts_goal and qs >= q_goal:
                    hit, hkey = r.date, r.key
                    break
            if hit is None:
                break
            hit_dates.append((hit, hkey))
        else:
            d, k = max(hit_dates)
            out.append((pax, d, k))
    return out


def rule_month_goal(att, p, start, end):
    """posts >= `posts` and Qs >= `q` within one calendar month, counting only workouts up to day `by_day`.
    Lands on the workout that completes the goal in the n_months-th qualifying month."""
    posts_goal, q_goal = int(p.get("posts", 12)), int(p.get("q", 1))
    by_day = int(p.get("by_day", 31))
    n_months = int(p.get("n_months", 1))
    df = _ao_filter(att, p).sort_values(["date", "event_id"])
    df = df[_mask(df["date"], lambda d: d.day <= by_day)]
    out = []
    for pax, g in df.groupby("pax"):
        hits, month, posts, qs, done = [], None, 0, 0, False
        for r in g.itertuples():
            m = (r.date.year, r.date.month)
            if m != month:
                month, posts, qs, done = m, 0, 0, False
            posts += 1
            qs += int(r.q)
            if not done and posts >= posts_goal and qs >= q_goal:
                done = True
                hits.append((r.date, r.key))
        if len(hits) >= n_months:
            d, k = hits[n_months - 1]
            out.append((pax, d, k))
    return out


def rule_networker(att, p, start, end):
    """Unique OTHER pax you have posted with inside one week or month. Everyone at an event you attended
    counts (whatever their role); `role` only decides which of YOUR workouts count. Counted per period."""
    n = int(p.get("n", 25))
    period = str(p.get("period", "week")).strip().lower()
    if period not in ("week", "month"):
        raise ValueError("period must be week or month")
    land = str(p.get("land", "cross")).strip().lower()
    everyone = _ao_filter(att, p)
    people_at = {ev: set(g) for ev, g in everyone.groupby("event_id")["pax"]}
    mine = _role_filter(everyone, p.get("role", "any")).sort_values(["date", "event_id"])

    def bucket(d):
        return d - dt.timedelta(days=d.weekday()) if period == "week" else (d.year, d.month)

    out = []
    for pax, g in mine.groupby("pax"):
        seen, cur, done, last = set(), None, False, None
        for r in g.itertuples():
            b = bucket(r.date)
            if b != cur:
                if land == "last" and done:
                    out.append((pax, last.date, last.key))
                seen, cur, done = set(), b, False
            seen |= people_at.get(r.event_id, set())
            seen.discard(pax)
            last = r
            if not done and len(seen) >= n:
                done = True
                if land != "last":
                    out.append((pax, r.date, r.key))
        if land == "last" and done:
            out.append((pax, last.date, last.key))
    return out


REGISTRY = {
    "month_goal": rule_month_goal,
    "networker": rule_networker,
    "event": rule_event,
    "month_112": rule_month_112,
    "n_in_day": rule_n_in_day,
    "week_pack": rule_week_pack,
    "distinct_ao": rule_distinct_ao,
}


def run_rule(rule_type, params, att, start, end):
    fn = REGISTRY.get(rule_type)
    if fn is None:
        raise ValueError(f"unknown rule_type '{rule_type}' (choose from: {', '.join(REGISTRY)})")
    return fn(att, params, start, end)
