"""
Rebuild data/stops.json, the offline stop list used for autocomplete.

Source: the official Swiss "service points" list (ATLAS) published by
opentransportdata.swiss via opendata.swiss. Only real public-transport stops
(stopPoint = true) in the chosen cantons are kept.

Usage:  python tools/build_stops.py            # Canton Zürich
        python tools/build_stops.py ZH AG SZ   # several cantons
"""

import csv
import io
import json
import os
import sys
import urllib.request

CATALOGUE = "https://ckan.opendata.swiss/api/3/action/package_show?id=service-point-v2"
FILE_NAME = "actual-date-swiss-service-point.csv"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "stops.json")
UA = {"User-Agent": "Mozilla/5.0 (transport-widget stop builder)"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()


def main(cantons):
    meta = json.loads(get(CATALOGUE))
    url = next(r["url"] for r in meta["result"]["resources"] if r["url"].endswith(FILE_NAME))
    print("downloading", url)
    text = get(url).decode("utf-8-sig")

    stops = {}
    for row in csv.DictReader(io.StringIO(text), delimiter=";"):
        if row["stopPoint"] != "true" or row["cantonAbbreviation"] not in cantons:
            continue
        name = row["designationOfficial"].strip()
        if name:
            stops[name] = {"name": name, "id": row["number"],
                           "modes": row["meansOfTransport"].lower().replace("|", ",")}

    result = sorted(stops.values(), key=lambda s: s["name"])
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"cantons": cantons, "source": url, "stops": result}, f,
                  ensure_ascii=False, indent=0)
    print(f"{len(result)} stops in {', '.join(cantons)} -> {os.path.normpath(OUT)}")


if __name__ == "__main__":
    main([c.upper() for c in sys.argv[1:]] or ["ZH"])
