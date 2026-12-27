#!/usr/bin/env python3
"""Prediction-market odds on Cuba. Standard library only; public read-only endpoints, no sign-in.

  odds.py fetch      read Polymarket, Kalshi and Metaculus; append to data/odds.jsonl; write data/odds-latest.json
  odds.py backfill   once: load each Polymarket contract's own price history into data/odds.jsonl
  odds.py readme     fetch, then rewrite the block between the odds markers in README.md, commit and push to main
                     (--dry-run prints the block and pushes nothing)

A contract is "live" only if its last good reading is under STALE_H hours old and it is still trading. Everything
else is labelled closed, expired or stale, and is never presented as a current price.
"""
import fcntl, json, os, re, subprocess, sys, time, urllib.parse, urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("ODDS_DATA", ROOT / "data"))
HIST, LATEST = DATA / "odds.jsonl", DATA / "odds-latest.json"
CLONE = Path.home() / ".local/share/cuba-odds/repo"   # used only by the daily push, so work in progress is never touched
STALE_H = 3
KEEP_DAYS = 14      # closed or vanished contracts stay on the page this long
ET = ZoneInfo("America/New_York")
GAMMA = os.environ.get("ODDS_GAMMA", "https://gamma-api.polymarket.com")
KALSHI = os.environ.get("ODDS_KALSHI", "https://api.elections.kalshi.com/trade-api/v2")
META = os.environ.get("ODDS_META", "https://www.metaculus.com/api")
HISTORY = "https://data-api.polymarket.com/v2/prices-history"

TOPICS = {"strike": "US military action", "regime": "Regime falls", "deal": "US–Cuba deal",
          "leader": "Díaz-Canel out", "sanctions": "Oil and sanctions", "union": "Cuba joins the US"}
EVENTS = {"us-strike-on-cuba-by": "strike", "will-the-us-invade-cuba-in-2026": "strike",
          "us-x-cuba-military-clash-in-2026": "strike", "cuban-regime-falls-in-2026": "regime",
          "us-x-cuba-economic-deal-by": "deal", "miguel-daz-canel-out-as-leader-of-cuba-by-june-30": "leader",
          "miguel-daz-canel-out-as-president-of-cuba-by-june-30": "leader",
          "us-announces-cuba-oil-sanction-relief-by-june-30": "sanctions"}
# New Polymarket events are picked up when the title names Cuba and matches one of these.
DISCOVER = [("strike", r"strike|invade|invasion|military|attack"), ("regime", r"regime|government fall|lose power"),
            ("leader", r"canel.*\bout\b"), ("deal", r"\bdeal\b"), ("sanctions", r"sanction|embargo")]
SERIES = {"KXSTATE51": "union", "KXTRADEDEALCUBA": "deal", "KXMEXCUBOIL": "sanctions", "KXDIAZOUT": "leader"}


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def get(url):
    for i in range(3):
        try:
            r = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (odds-reader)", "Accept": "application/json"})
            with urllib.request.urlopen(r, timeout=25) as f:
                return json.load(f)
        except Exception:
            if i == 2:
                raise
            time.sleep(3 * (i + 1))


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() if s else None


def polymarket():
    events, found, errors = dict(EVENTS), {}, []
    try:
        for e in get(f"{GAMMA}/public-search?q=cuba&limit_per_type=50&events_status=active").get("events") or []:
            t = e.get("title", "").lower()
            topic = next((k for k, rx in DISCOVER if re.search(rx, t)), None)
            if "cuba" in t and topic and e["slug"] not in events:
                found[e["slug"]] = topic
    except Exception as ex:
        errors.append(f"search: {ex}")
    rows = []
    for slug, topic in {**events, **found}.items():
        try:
            evs = get(f"{GAMMA}/events?slug={urllib.parse.quote(slug)}")
            if not evs:
                raise ValueError("event not returned")
            for m in evs[0]["markets"]:
                out, px = json.loads(m.get("outcomes") or "[]"), json.loads(m.get("outcomePrices") or "[]")
                if "Yes" not in out or len(px) != len(out):
                    continue
                i = out.index("Yes")
                rows.append({"id": "pm:" + m["slug"], "src": "Polymarket", "topic": topic, "title": m["question"].strip(),
                             "url": f"https://polymarket.com/event/{slug}", "p": num(px[i]), "bid": num(m.get("bestBid")),
                             "ask": num(m.get("bestAsk")), "vol": num(m.get("volume")), "end": ts(m.get("endDate")),
                             "closed": bool(m.get("closed")), "token": json.loads(m.get("clobTokenIds") or "[null]")[i]})
        except Exception as ex:
            errors.append(f"{slug}: {ex}")
    return rows, errors


def kalshi():
    rows, errors = [], []
    for s, topic in SERIES.items():
        try:
            for m in get(f"{KALSHI}/markets?series_ticker={s}&limit=200")["markets"]:
                if s == "KXSTATE51" and not m["ticker"].endswith("-CU"):
                    continue
                bid, ask, last = (num(m.get(k)) for k in ("yes_bid_dollars", "yes_ask_dollars", "last_price_dollars"))
                mid = (bid + ask) / 2 if bid and ask and ask - bid <= 0.10 else last
                sub = (m.get("yes_sub_title") or "").strip()
                title = m["title"].strip()
                if sub and sub.lower() not in title.lower():
                    title += f" ({sub})"
                rows.append({"id": "ks:" + m["ticker"], "src": "Kalshi", "topic": topic, "title": title,
                             "url": f"https://kalshi.com/markets/{s.lower()}", "p": mid, "bid": bid, "ask": ask,
                             "vol": num(m.get("volume_fp")), "end": ts(m.get("close_time")),
                             "closed": m.get("status") not in ("active", "open")})
        except Exception as ex:
            errors.append(f"{s}: {ex}")
    return rows, errors


def metaculus():
    """The community forecast is withheld without sign-in, so only question metadata is kept."""
    try:
        out = []
        for q in get(f"{META}/posts/?search=cuba&limit=40")["results"]:
            if "cuba" in q["title"].lower() and q.get("status") == "open":
                out.append({"title": q["title"], "url": f"https://www.metaculus.com/questions/{q['id']}/",
                            "forecasters": q.get("nr_forecasters")})
        return out, [] if out else ["no open Cuba questions returned"]
    except Exception as ex:
        return [], [f"search: {ex}"]


def load_latest():
    try:
        return json.loads(LATEST.read_text())
    except FileNotFoundError:
        return {"contracts": [], "sources": {}, "metaculus": []}


def save(obj):
    tmp = LATEST.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False))
    tmp.replace(LATEST)


def fetch():
    DATA.mkdir(exist_ok=True)
    lock = (DATA / "odds.lock").open("w")     # the hourly and daily jobs can both start at boot
    fcntl.flock(lock, fcntl.LOCK_EX)
    now, old = time.time(), load_latest()
    known, sources, lines = {c["id"]: c for c in old["contracts"]}, dict(old["sources"]), []
    for name, fn in (("Polymarket", polymarket), ("Kalshi", kalshi)):
        rows, errors = fn()
        for r in rows:
            prev = known.get(r["id"])
            if r["closed"] and not prev:
                continue                      # closed before this tracker began
            if r["closed"]:
                known[r["id"]] = {**prev, "closed": True, "closed_seen": prev.get("closed_seen") or now, "result": r["p"]}
                continue
            if r["p"] is None:
                errors.append(f"{r['id']}: no price")
                continue
            known[r["id"]] = {**r, "t": now}
            lines.append({"t": int(now), **{k: r[k] for k in ("id", "p", "bid", "ask", "vol")}})
        s = sources.get(name, {})
        sources[name] = {"tried": now, "ok": now if rows else s.get("ok"), "errors": errors}
        for e in errors:
            log(f"FAIL {name} {e}")
    meta, errors = metaculus()
    s = sources.get("Metaculus", {})
    sources["Metaculus"] = {"tried": now, "ok": now if meta else s.get("ok"), "errors": errors}
    for e in errors:
        log(f"FAIL Metaculus {e}")
    with HIST.open("a") as f:
        f.writelines(json.dumps(x) + "\n" for x in lines)
    save({"contracts": list(known.values()), "sources": sources, "metaculus": meta or old["metaculus"]})
    log(f"read {len(lines)} open contracts")
    return bool(lines)


def state(c, now=None):
    now = now or time.time()
    if c.get("closed"):
        return "closed"
    if c.get("end") and c["end"] < now:
        return "expired"
    return "live" if now - c["t"] < STALE_H * 3600 else "stale"


def view(now=None):
    """Latest contracts with their state, for the page and the README."""
    now, d = now or time.time(), load_latest()
    rows = [{**c, "state": state(c, now), "thin": (c.get("vol") or 0) < 10000 or
             bool(c.get("bid") and c.get("ask") and c["ask"] - c["bid"] >= 0.10)} for c in d["contracts"]]
    rows = [c for c in rows if c["state"] in ("live", "stale") and now - c["t"] < KEEP_DAYS * 86400 or
            now - (c.get("closed_seen") or c.get("end") or 0) < KEEP_DAYS * 86400 and c["state"] in ("closed", "expired")]
    order = list(TOPICS)
    rows.sort(key=lambda c: (order.index(c["topic"]), c["src"] != "Polymarket", c["url"], c.get("end") or 0))
    for c in rows:
        c.pop("token", None)
        c["title"] = label(c)
    return {"now": now, "stale_hours": STALE_H, "topics": TOPICS, "contracts": rows, "sources": d["sources"],
            "metaculus": d["metaculus"]}


def label(c):
    """Contract title, with the year added when the market leaves it out."""
    if re.search(r"20\d\d", c["title"]) or not c.get("end"):
        return c["title"]
    return f"{c['title']} ({datetime.fromtimestamp(c['end'], ET):%Y})"


def featured(rows):
    """One contract per headline topic for the chart: most traded for a strike, latest deadline for the others."""
    out = []
    for topic, key in (("strike", lambda c: c.get("vol") or 0), ("regime", lambda c: c.get("end") or 0),
                       ("deal", lambda c: c.get("end") or 0)):
        pool = [c for c in rows if c["topic"] == topic and c["src"] == "Polymarket"]
        pool = [c for c in pool if c["state"] == "live"] or pool
        if pool:
            out.append(max(pool, key=key))
    return out


def api():
    v = view()
    pick = featured(v["contracts"])
    h = history([c["id"] for c in pick])
    v["chart"] = [{"id": c["id"], "topic": c["topic"], "title": c["title"], "state": c["state"], "points": h[c["id"]]}
                  for c in pick]
    return v


def history(ids, days=120):
    since, out = time.time() - days * 86400, {i: [] for i in ids}
    if HIST.exists():
        with HIST.open() as f:
            for line in f:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if r["id"] in out and r["t"] >= since:
                    out[r["id"]].append([r["t"], r["p"]])
    return {i: sorted(v) for i, v in out.items()}


def backfill():
    have = set()
    if HIST.exists():
        have = {json.loads(x)["id"] for x in HIST.open() if '"src": "history"' in x}
    n = 0
    with HIST.open("a") as f:
        for c in load_latest()["contracts"]:
            if not c.get("token") or c["id"] in have:
                continue
            # 12-hourly over the contract's life, then hourly for the last 14 days (the API allows 15 per request)
            cut, base = int(time.time()) - 14 * 86400, f"{HISTORY}?token_id={c['token']}&limit=1000"
            pts = [h for h in get(f"{base}&interval=max")["data"] if h["timestamp"] < cut]
            pts += get(f"{base}&start={cut}&end={cut + 14 * 86400}&bucketSeconds=3600")["data"]
            for h in pts:
                if h["resolution_seconds"]:
                    f.write(json.dumps({"t": h["timestamp"], "id": c["id"], "p": h["price"], "src": "history"}) + "\n")
                    n += 1
            time.sleep(0.2)
    log(f"backfilled {n} points")


def pct(p):
    v = round(p * 100, 6)
    return "<1%" if v < 1 else ">99%" if v > 99 else f"{int(v + 0.5)}%"   # halves round up, as on the page


def when(t):
    d = datetime.fromtimestamp(t, ET)
    return f"{d.day} {d:%B %Y, %H:%M} ET"


def block():
    v = view()
    live = [c for c in v["contracts"] if c["state"] == "live"]
    out = ["<!-- odds:start (written daily by tracker/odds.py; edits here are overwritten) -->"]
    if live:
        out.append(f"**As of {when(max(c['t'] for c in live))}.** Refreshed once a day; the tracker page refreshes hourly.")
    else:
        out.append(f"**No current prices.** The last refresh, on {when(v['now'])}, could not read the markets. "
                   "The figures below are old readings.")
    out += ["", "| Topic | Contract | Implied probability | Bid–ask | Volume | Market |", "|---|---|---|---|---|---|"]
    for c in v["contracts"]:
        if c["state"] == "live":
            p = f"**{pct(c['p'])}**" + (" (thin)" if c["thin"] else "")
        elif c["state"] == "stale":
            p = f"stale: {pct(c['p'])} on {when(c['t'])}"
        elif c["state"] == "closed":
            p = "closed" + {1.0: ", resolved Yes", 0.0: ", resolved No"}.get(c.get("result"), "")
        else:
            p = "deadline passed, awaiting result"
        ba = f"{c['bid']*100:.0f}–{c['ask']*100:.0f}%" if c["state"] == "live" and c.get("bid") and c.get("ask") else ""
        vol = c.get("vol") or 0
        unit = "$" if c["src"] == "Polymarket" else ""
        vs = f"{unit}{vol/1e6:.1f}M" if vol >= 1e6 else f"{unit}{vol/1e3:.0f}k" if vol >= 1e3 else f"{unit}{vol:.0f}"
        out.append(f"| {TOPICS[c['topic']]} | {c['title'].replace('|', '/')} | {p} | {ba} | "
                   f"{vs}{'' if unit else ' contracts'} | [{c['src']}]({c['url']}) |")
    out += ["", "Thin: under 10,000 traded, or a bid–ask gap of 10 points or more. Prices are market-implied "
            "probabilities, not forecasts made by this research."]
    if v["metaculus"]:
        out += ["", "Metaculus shows its forecasts only to signed-in users, so they are not included. Open questions: " +
                "; ".join(f"[{q['title']}]({q['url']})" for q in v["metaculus"]) + "."]
    for n, s in v["sources"].items():
        if s["errors"] and n != "Metaculus":
            out += ["", f"{n}: part of the last refresh failed ({len(s['errors'])} request(s))."]
    return "\n".join(out + ["<!-- odds:end -->"])


def git(*a, cwd=CLONE):
    r = subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, timeout=180)
    if r.returncode:
        raise RuntimeError(f"git {a[0]}: {r.stderr.strip()[-400:]}")
    return r.stdout.strip()


def readme(dry=False):
    fetch()
    new = block()
    if dry:
        return print(new)
    main = ROOT.parent
    if not (CLONE / ".git").exists():
        CLONE.parent.mkdir(parents=True, exist_ok=True)
        git("clone", "-q", "--branch", "main", git("remote", "get-url", "origin", cwd=main), str(CLONE), cwd=main)
    for k in ("user.name", "user.email"):
        git("config", k, git("config", k, cwd=main))
    for attempt in range(3):                  # someone else may push in between: start again from the new main
        git("fetch", "-q", "origin", "main")
        git("reset", "-q", "--hard", "origin/main")
        f = CLONE / "README.md"
        text, n = re.subn(r"<!-- odds:start.*?<!-- odds:end -->", lambda m: new, f.read_text(), flags=re.S)
        if n != 1:
            raise RuntimeError(f"expected one odds block in README.md, found {n}")
        f.write_text(text)
        if not git("status", "--porcelain"):
            return log("README unchanged")
        git("commit", "-q", "-m", f"README: market odds as of {datetime.now(ET):%Y-%m-%d}", "--", "README.md")
        try:
            git("push", "-q", "origin", "HEAD:main")
            break
        except RuntimeError as ex:
            log(f"push attempt {attempt + 1}: {ex}")
            if attempt == 2:
                raise
    log("pushed", git("rev-parse", "--short", "HEAD"))
    try:
        git("pull", "-q", "--ff-only", "origin", "main", cwd=main)
    except RuntimeError as ex:
        log(f"note: {main} not fast-forwarded: {ex}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "fetch":
        sys.exit(0 if fetch() else 1)
    elif cmd == "backfill":
        backfill()
    elif cmd == "readme":
        readme("--dry-run" in sys.argv)
    else:
        sys.exit(__doc__)
