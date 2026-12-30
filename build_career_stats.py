"""Build career_stats_data.js from SimRacerHub league_id=1810 all-time race data."""
import json
import os
import re
import ssl
import urllib.request
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SRH_URL = "https://simracerhub.com/league_stats.php?league_id=1810"


def norm_name(name):
    if not name:
        return ""
    return re.sub(r"[^A-Z0-9]", "", name.upper().strip())


def main():
    ctx = ssl._create_unverified_context()
    req = urllib.request.Request(SRH_URL, headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(req, context=ctx, timeout=25).read().decode("utf-8", errors="ignore")

    pos = html.find('"drivers":')
    if pos == -1:
        raise RuntimeError("Could not locate drivers JSON in SimRacerHub league_stats.php")
    s_start = html.rfind("<script", 0, pos)
    brace = html.find("{", s_start)
    obj, _ = json.JSONDecoder().raw_decode(html[brace:])

    races = obj.get("races", {})
    valid_race_ids = {
        rid for rid, r in races.items()
        if r.get("count_stats", "Y") == "Y"
    }

    drivers_raw = obj.get("drivers", {})
    agg = {}
    for rp in obj.get("rps", {}).values():
        if rp.get("race_id") not in valid_race_ids:
            continue
        did = str(rp.get("driver_id") or "")
        if not did:
            continue
        dinfo = drivers_raw.get(did, {})
        if dinfo.get("driver_is_ai") == "Y":
            continue

        try:
            fin = int(rp.get("finish_pos") or 0)
        except ValueError:
            fin = 0
        try:
            qual = int(rp.get("qualify_pos") or 0)
        except ValueError:
            qual = 0
        try:
            led = int(rp.get("laps_led") or 0)
        except ValueError:
            led = 0

        if did not in agg:
            agg[did] = {
                "driverId": int(did),
                "name": dinfo.get("driver_name", "").strip(),
                "starts": 0,
                "wins": 0,
                "top5": 0,
                "top10": 0,
                "poles": 0,
                "lapsLed": 0,
                "finishSum": 0,
                "finishCount": 0,
            }

        entry = agg[did]
        entry["starts"] += 1
        if fin == 1:
            entry["wins"] += 1
        if 1 <= fin <= 5:
            entry["top5"] += 1
        if 1 <= fin <= 10:
            entry["top10"] += 1
        if qual == 1:
            entry["poles"] += 1
        entry["lapsLed"] += led
        if fin > 0:
            entry["finishSum"] += fin
            entry["finishCount"] += 1

    # Verified pre-SimRacerHub career adjustments (preserved across future rebuilds)
    MANUAL_CAREER_ADJUSTMENTS = {
        "39651": {"wins": 1},  # Terry Kondas: 1 win in a season missing from SimRacerHub
    }

    by_id = {}
    by_name = {}
    for did, e in agg.items():
        adj = MANUAL_CAREER_ADJUSTMENTS.get(did, {})
        avg_fin = round(e["finishSum"] / e["finishCount"], 1) if e["finishCount"] > 0 else 0.0
        rec = {
            "driverId": e["driverId"],
            "name": e["name"],
            "starts": e["starts"] + adj.get("starts", 0),
            "wins": e["wins"] + adj.get("wins", 0),
            "top5": e["top5"] + adj.get("top5", 0),
            "top10": e["top10"] + adj.get("top10", 0),
            "poles": e["poles"] + adj.get("poles", 0),
            "lapsLed": e["lapsLed"] + adj.get("lapsLed", 0),
            "avgFinish": avg_fin,
        }
        by_id[did] = rec
        nk = norm_name(e["name"])
        if nk:
            by_name[nk] = rec

    payload = {
        "generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source": SRH_URL,
        "racesCounted": len(valid_race_ids),
        "byId": by_id,
        "byName": by_name,
    }

    out_path = os.path.join(BASE_DIR, "career_stats_data.js")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("const careerStatsData = " + json.dumps(payload, indent=2) + ";\n")

    print(f"Wrote {out_path}: {len(valid_race_ids)} races, {len(by_id)} drivers")
    for test_name in (
        "BENJAMINILACY", "NICKNICKERSON", "KEVINFOSTER", "JONATHONPLATT",
        "MARKALANBIVENS", "EDDIEHAGIGH", "RICKYHARTJR", "BRETGUZIK",
        "DANIELGRYCE", "CARLHANDWERK", "DAVISCARROLL"
    ):
        r = by_name.get(test_name)
        print(" ", test_name, "->", r)


if __name__ == "__main__":
    main()
