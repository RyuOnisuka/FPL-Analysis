#!/usr/bin/env python3
"""
Read-only FPL summary helper for fpl_data.json.
Prints current GW status, squad performance, SMBC Phase/Classic standings,
and upcoming 3-GW fixtures + top form transfer targets.
"""

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from typing import Optional

BKK = timezone(timedelta(hours=7))
SMBC_LEAGUE_ID = "63159"


def get_phase_bounds(gw: int):
    if gw <= 10:
        return 1, 1, 10
    if gw <= 20:
        return 2, 11, 20
    if gw <= 30:
        return 3, 21, 30
    return 4, 31, 38


def fmt_bkk(iso_str: Optional[str]) -> str:
    if not iso_str:
        return "TBD"
    dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00")).astimezone(BKK)
    return dt.strftime("%a %Y-%m-%d %H:%M BKK")


def main() -> int:
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_path = os.path.join(repo_root, "fpl_data.json")
    with open(data_path, "r", encoding="utf-8") as f:
        d = json.load(f)

    team_id = d.get("team_id", 4554263)
    cur_gw = d["current_gw"]
    events = {e["id"]: e for e in d["bootstrap"]["events"]}
    teams = {t["id"]: t["short_name"] for t in d["bootstrap"]["teams"]}
    els = {e["id"]: e for e in d["bootstrap"]["elements"]}
    live_stats = {x["id"]: x["stats"] for x in d.get("live", {}).get("elements", [])}

    cur_ev = events.get(cur_gw, {})
    next_gw = cur_gw + 1
    next_ev = events.get(next_gw)
    print(
        f"GW{cur_gw}: finished={cur_ev.get('finished')} "
        f"data_checked={cur_ev.get('data_checked')} "
        f"avg={cur_ev.get('average_entry_score')} "
        f"high={cur_ev.get('highest_score')}"
    )
    if next_ev:
        print(f"GW{next_gw} deadline: {fmt_bkk(next_ev.get('deadline_time'))}")

    entry = d.get("entry", {})
    picks_obj = d.get("picks", {})
    eh = picks_obj.get("entry_history", {})
    picks = picks_obj.get("picks", [])
    bank = eh.get("bank", 0) / 10
    deadline_val = eh.get("value", 0) / 10
    live_squad_sum = sum(els[pk["element"]]["now_cost"] for pk in picks if pk["element"] in els) / 10
    live_val = max(deadline_val, live_squad_sum + bank)

    print(
        f"Team: {entry.get('name')} ({team_id}) | "
        f"Overall: {entry.get('summary_overall_points')} | "
        f"GW{cur_gw}: {entry.get('summary_event_points')} | "
        f"Rank: {entry.get('summary_overall_rank')} | "
        f"Bench: {eh.get('points_on_bench', 0)}"
    )
    print(
        f"Bank: £{bank:.1f}m | Deadline Value: £{deadline_val:.1f}m | "
        f"Live Value: £{live_val:.1f}m | "
        f"Transfers GW{cur_gw}: {eh.get('event_transfers', 0)} "
        f"(Hit: {eh.get('event_transfers_cost', 0)})"
    )
    print(f"Active chip GW{cur_gw}: {picks_obj.get('active_chip')}")
    chips = d.get("history", {}).get("chips", [])
    print("Chips used:", [(c.get("name"), c.get("event")) for c in chips])

    # Free transfers entering next GW (matches renderHeaderAndStats loop)
    ft = 1
    history_rows = d.get("history", {}).get("current", [])
    for i in range(1, len(history_rows)):
        r = history_rows[i]
        chip = next((c["name"] for c in chips if c["event"] == r["event"]), None)
        if chip in ("wildcard", "freehit"):
            ft = max(1, ft)
        else:
            ft = min(5, max(0, ft - (r.get("event_transfers") or 0)) + 1)
    print(f"Free Transfers entering GW{next_gw}: {ft}")

    # Current GW fixtures map
    cur_fix = [f for f in d.get("fixtures", []) if f.get("event") == cur_gw]
    fix_by_team = {}
    for f in cur_fix:
        ko = fmt_bkk(f.get("kickoff_time"))
        fix_by_team[f["team_h"]] = (
            teams[f["team_a"]], "H", f["team_h_difficulty"],
            f["finished"], f["started"], ko, f["team_h_score"], f["team_a_score"],
        )
        fix_by_team[f["team_a"]] = (
            teams[f["team_h"]], "A", f["team_a_difficulty"],
            f["finished"], f["started"], ko, f["team_a_score"], f["team_h_score"],
        )

    print(f"\n--- GW{cur_gw} SQUAD BREAKDOWN ---")
    for pk in picks:
        p = els[pk["element"]]
        s = live_stats.get(pk["element"], {})
        fx = fix_by_team.get(p["team"])
        if fx:
            fx_s = f"{fx[0]}({fx[1]},{fx[2]}) fin={fx[3]} sta={fx[4]} {fx[5]} {fx[6]}-{fx[7]}"
        else:
            fx_s = "BLANK"
        print(
            f"{pk['position']:2d} id={p['id']:3d} {p['web_name']:12s} {teams[p['team']]} "
            f"£{p['now_cost']/10:.1f} st={p['status']} x{pk['multiplier']} | "
            f"pts={s.get('total_points', 0):2d} min={s.get('minutes', 0):2d} "
            f"G={s.get('goals_scored', 0)} A={s.get('assists', 0)} "
            f"CS={s.get('clean_sheets', 0)} B={s.get('bonus', 0)} | {fx_s}"
        )
        if p.get("news"):
            print(f"    NEWS: {p['news']}")

    print(f"\n--- GW{cur_gw} UNFINISHED FIXTURES ---")
    unfinished = [f for f in cur_fix if not f.get("finished")]
    if not unfinished:
        print("  None (all finished)")
    for f in unfinished:
        print(
            f"  {teams[f['team_h']]} vs {teams[f['team_a']]} | "
            f"started={f['started']} ko={fmt_bkk(f.get('kickoff_time'))}"
        )

    # SMBC League standings (Phase + Classic)
    phase_num, p_start, p_end = get_phase_bounds(cur_gw)
    smbc_res = d.get("league_standings", {}).get(SMBC_LEAGUE_ID, {}).get("standings", {}).get("results", [])
    lh = d.get("smbc_histories", {})
    print(f"\n--- SMBC LEAGUE #{SMBC_LEAGUE_ID} (Phase {phase_num}: GW{p_start}-{p_end} & Classic) ---")
    rows = []
    for r in smbc_res:
        h = lh.get(str(r["entry"]), {}).get("current", [])
        phase_pts = sum(x["points"] - x["event_transfers_cost"] for x in h if p_start <= x["event"] <= p_end)
        cur_pts = next((x["points"] for x in h if x["event"] == cur_gw), r.get("event_total", 0))
        cur_hit = next((x["event_transfers_cost"] for x in h if x["event"] == cur_gw), 0)
        rows.append((phase_pts, cur_pts, cur_hit, r["entry_name"], r["rank"], r["total"], r["entry"]))
    for i, (pp, cp, ch, name, rk, tot, eid) in enumerate(sorted(rows, reverse=True), 1):
        mark = " <-- YOU" if eid == team_id else ""
        print(f"P{phase_num}#{i:2d} {name:20s}: {pp:3d} (GW{cur_gw}:{cp:2d}, hit:{ch}) | Classic#{rk:2d} ({tot}){mark}")

    # Next 3 GWs fixtures for squad teams
    end_gw = min(38, next_gw + 2)
    squad_ids = {pk["element"] for pk in picks}
    squad_teams = sorted({teams[els[i]["team"]] for i in squad_ids})
    print(f"\n--- GW{next_gw}-{end_gw} FIXTURES FOR SQUAD TEAMS ---")
    for tname in squad_teams:
        tid = next(k for k, v in teams.items() if v == tname)
        fs = sorted(
            [f for f in d["fixtures"] if f.get("event") and next_gw <= f["event"] <= end_gw and (f["team_h"] == tid or f["team_a"] == tid)],
            key=lambda x: x["event"],
        )
        parts = [
            f"GW{f['event']}:{teams[f['team_a']]}(H,{f['team_h_difficulty']})"
            if f["team_h"] == tid
            else f"GW{f['event']}:{teams[f['team_h']]}(A,{f['team_a_difficulty']})"
            for f in fs
        ]
        print(f"{tname:3s} | " + " | ".join(parts))

    # Top form targets by position
    print(f"\n--- TOP FORM TARGETS (GW{next_gw}-{end_gw}) ---")
    for pos_id, pos_name in [(1, "GKP"), (2, "DEF"), (3, "MID"), (4, "FWD")]:
        cands = [
            e for e in d["bootstrap"]["elements"]
            if e["element_type"] == pos_id and e["status"] == "a" and e["id"] not in squad_ids and e["minutes"] >= 600
        ]
        cands.sort(key=lambda x: (float(x["form"] or 0), x["total_points"]), reverse=True)
        print(f"\n{pos_name}:")
        for e in cands[:5]:
            tid = e["team"]
            t = teams[tid]
            fs = sorted(
                [f for f in d["fixtures"] if f.get("event") and next_gw <= f["event"] <= end_gw and (f["team_h"] == tid or f["team_a"] == tid)],
                key=lambda x: x["event"],
            )
            fxs = ",".join(
                f"{teams[f['team_a']]}(H,{f['team_h_difficulty']})"
                if f["team_h"] == tid
                else f"{teams[f['team_h']]}(A,{f['team_a_difficulty']})"
                for f in fs
            )
            print(
                f"  id={e['id']:3d} {e['web_name']:14s} {t} £{e['now_cost']/10:.1f} "
                f"form={e['form']:>4s} tot={e['total_points']:3d} min={e['minutes']:4d} | {fxs}"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
