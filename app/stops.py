"""The offline stop list and the typo-tolerant stop search."""

from .base import *  # noqa: F401,F403


# ------------------------------------------------------------ stop search
def norm(s):
    s = unicodedata.normalize("NFKD", s.lower().replace("ß", "ss"))
    return "".join(c for c in s if not unicodedata.combining(c))


def tokens(s):
    return [t for t in re.split(r"[^a-z0-9]+", norm(s)) if t]


def load_stops():
    try:
        with open(STOPS_FILE, encoding="utf-8") as f:
            data = json.load(f)["stops"]
    except (OSError, ValueError, KeyError):
        log("stops database missing - run tools/build_stops.py")
        return []
    return [(s["name"], tokens(s["name"]), " ".join(tokens(s["name"]))) for s in data]


# official names abbreviate these ("..., Bahnhof N", "Bhf")
ALIASES = {"nord": "n", "sued": "s", "sud": "s", "ost": "o", "west": "w",
           "bhf": "bahnhof", "hbf": "hb", "zuerich": "zurich"}


def find_stops(stops, query, n=12):
    """Rank stop names for a typed query: accent/case-insensitive, tolerant of typos."""
    q = [ALIASES.get(t, t) for t in tokens(query)]
    if not q:
        return []
    hits = []
    for name, toks, joined in stops:
        total = 0
        for t in q:
            best = None
            for nt in toks:
                if nt.startswith(t):
                    best = 0
                    break
                if t in nt:
                    best = 1
                elif (best is None and len(t) >= 4 and nt[0] == t[0] and
                      SequenceMatcher(None, t, nt[:len(t)]).ratio() >= 0.75):
                    best = 2
            if best is None:
                break
            total += best
        else:
            hits.append((total, 0 if joined.startswith(q[0]) else 1, len(name), name))
    hits.sort()
    return [h[3] for h in hits[:n]]
