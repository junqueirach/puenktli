"""Talking to transport.opendata.ch, and choosing what a trip shows and when."""

from .base import *  # noqa: F401,F403
from .lines import *  # noqa: F401,F403


# -------------------------------------------------------------------- API
def api_get(path, params):
    url = f"{API}/{path}?{urllib.parse.urlencode(params, doseq=True)}"
    req = urllib.request.Request(url, headers={"User-Agent": "puenktli"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def ptime(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%S%z") if s else None


def short(name):
    return (name or "").replace("Zürich ", "")


def departure_info(stop):
    """planned time, real (live) time, delay, has-live-data for an API 'stop' object."""
    planned = ptime(stop.get("departure"))
    live = ptime((stop.get("prognosis") or {}).get("departure"))
    if planned is None:
        return None
    delay = int((live - planned).total_seconds() // 60) if live else 0
    return planned, live or planned, delay, live is not None


def parse_connection(c):
    legs, first = [], None
    for s in c.get("sections") or []:
        j = s.get("journey")
        if not j:
            continue  # walking section
        if first is None:
            first = s["departure"]
        legs.append({"line": line_name(j.get("category"), j.get("number")),
                     "badge": badge(j.get("category"), j.get("number"), j.get("operator")),
                     "from": s["departure"]["station"].get("name") or "?",
                     "to": s["arrival"]["station"].get("name") or "?"})
    info = departure_info(first) if first else None
    if not info:
        return None
    planned, dep, delay, live = info
    to = c.get("to") or {}
    arr_planned = ptime(to.get("arrival"))
    arr = ptime((to.get("prognosis") or {}).get("arrival")) or arr_planned
    # A route option is identified by the FIRST vehicle you board and where you board
    # it ("S11: Zürich Stadelhofen"); whatever change follows is picked per departure.
    return {"sig": f"{legs[0]['line']}: {legs[0]['from']}",
            "path": " | ".join(f"{l['line']}: {l['from']} > {l['to']}" for l in legs),
            "lines": " › ".join(l["line"] for l in legs), "start": legs[0]["from"],
            "badges": [l["badge"] for l in legs],
            "via": ", ".join(short(l["from"]) for l in legs[1:]), "dest": "",
            "planned": planned, "dep": dep, "delay": delay, "live": live, "arr": arr,
            "arr_planned": arr_planned,
            "minutes": int((arr_planned - planned).total_seconds() // 60) if arr_planned else None,
            "transfers": len(legs) - 1}


def parse_board(d, stop_name):
    info = departure_info(d.get("stop") or {})
    if not info:
        return None
    planned, dep, delay, live = info
    line = line_name(d.get("category"), d.get("number"))
    return {"sig": f"{line} → {d.get('to')}", "path": "", "lines": line, "start": stop_name,
            "board": True,
            "badges": [badge(d.get("category"), d.get("number"), d.get("operator"))],
            "via": "",
            "dest": d.get("to") or "", "planned": planned, "dep": dep, "delay": delay,
            "live": live, "arr": None, "arr_planned": None, "minutes": None, "transfers": 0}


def fetch_trip(trip, times, limit, filtered=True, need=0):
    """All departures for a trip, for each start time, de-duplicated and sorted by real time.
    When one departure has several onward connections, the earliest arrival wins.
    filtered: a stop board asks only for the kinds of vehicle its ticked lines are.
    need: a stop board with ticks reads further ahead (up to 3 pages) until it has this
    many departures of its ticked lines at each stop, so a rare line still shows."""
    best = {}

    def add(p):
        if not p:
            return
        key = (p["start"] if p.get("board") else "", p["sig"], p["planned"])
        old = best.get(key)
        if old is None or (p["arr"] and old["arr"] and p["arr"] < old["arr"]):
            best[key] = p

    watch = set(trip.get("watch") or [])
    modes = board_transportations(watch) if filtered else []
    for when in times:
        if trip["mode"] == "board":
            for stop in trip["stops"]:
                at = when
                for _ in range(3 if need and watch else 1):
                    params = {"station": stop, "limit": limit,
                              "datetime": at.strftime("%Y-%m-%d %H:%M")}
                    if modes:
                        params["transportations[]"] = modes
                    data = api_get("stationboard", params)
                    name = (data.get("station") or {}).get("name") or stop
                    deps = data.get("stationboard") or []
                    for d in deps:
                        add(parse_board(d, name))
                    hits = sum(1 for p in best.values()
                               if p.get("start") == name and watch_keys(p) & watch)
                    last = ptime(((deps[-1] if deps else {}).get("stop") or {}).get("departure"))
                    if hits >= need or len(deps) < limit * 0.9 or last is None:
                        break
                    at = last.astimezone().replace(tzinfo=None)  # the next stretch
        else:
            data = api_get("connections", {"from": trip["from"], "to": trip["to"],
                                           "limit": min(limit, 16),
                                           "date": when.strftime("%Y-%m-%d"),
                                           "time": when.strftime("%H:%M")})
            for c in data.get("connections") or []:
                add(parse_connection(c))
    return sorted(best.values(), key=lambda p: p["dep"])


# ---- what a trip watches. Route: the first vehicle and where you board it ("S11: Zürich
# Altstetten"). Stop board, per stop: "Zürich HB | Bus 31" (any direction) or
# "Zürich HB | Bus 31 → Hegibachplatz" (one direction). 0.2.0 saved "Bus 31 → Hegibachplatz",
# which still matches, at any stop.
def line_key(stop, line, dest=None):
    return f"{stop} | {line}" + (f" → {dest}" if dest else "")


def watch_keys(c):
    """The ticks a departure answers to."""
    if not c.get("board"):
        return {c["sig"]}
    return {c["sig"], line_key(c["start"], c["lines"]), line_key(c["start"], c["lines"], c["dest"])}


def board_transportations(watch):
    """The kinds of vehicle a stop board's ticks need, for the API's filter: at a busy
    stop, asking only for buses reaches hours further ahead. Empty (no filter) when
    nothing is ticked or a tick is in the 0.2.0 form."""
    modes = set()
    for k in watch:
        if " | " not in k:
            return []
        modes.add(line_mode(k.split(" | ", 1)[1].split(" → ")[0]))
    if "other" in modes:  # not sure what the API calls it: no filter, so nothing is lost
        return []
    return sorted(modes)


def is_detour(c, items):
    """True when another option leaves no earlier, arrives no later and changes less
    often, by the timetable (e.g. Bus 80 to the stop where the same Bus 485 passes,
    next to the direct 485). Timetable times, so rows don't come and go with delays."""
    if c.get("arr_planned") is None or not c["transfers"]:
        return False
    return any(o is not c and o["transfers"] < c["transfers"] and
               o["planned"] >= c["planned"] and o.get("arr_planned") is not None and
               o["arr_planned"] <= c["arr_planned"] for o in items)


def drop_detours(items):
    """items without detours. A detour makes no sense, so it goes even when ticked."""
    return [c for c in items if not is_detour(c, items)]


def visible(items, trip):
    """The departures a trip lists: its ticked options (every option when none is
    ticked), only direct ones if the trip asks for that, and no detours. Detours are
    judged against every connection found, ticked or not: a faster or equally fast
    option with fewer changes always wins."""
    watch = set(trip.get("watch") or [])
    direct = trip.get("mode") == "route" and trip.get("direct")
    return [c for c in drop_detours(items) if (not watch or watch_keys(c) & watch) and
            (not direct or c["transfers"] == 0)]


def sig_text(sig):
    return sig.replace(" > ", " → ").replace(" | ", ",  then ")


# ------------------------------------------------------------ trip timing
def parse_hhmm(s):
    h, m = s.strip().split(":")
    return dtime(int(h), int(m))


def trip_window(trip, day):
    target = datetime.combine(day, parse_hhmm(trip["time"])).astimezone()
    return (target - timedelta(minutes=int(trip["before"])), target,
            target + timedelta(minutes=int(trip["after"])))


def leave_colour(minutes_left, walk, buffer):
    """green: time to spare · orange: leave within `buffer` min · red: leave now / run."""
    slack = minutes_left - walk
    if slack <= 0:
        return LATE
    if slack <= buffer:
        return WARN
    return OK


def trip_ready(t):
    return bool(t["stops"]) if t["mode"] == "board" else bool(t["from"] and t["to"])
