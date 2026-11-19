"""The Dashboard's live snapshot: what the bot is doing now, read from the run DB (read-only, `?mode=ro`).

Pure reads with bounded queries (the latest turn row, the newest decisions and events), so the app never holds a lock
the bot needs. Any sqlite error gives the previous snapshot back marked stale: the Dashboard keeps showing the last
good numbers instead of blanking while the bot writes.
"""

from __future__ import annotations

import json
import sqlite3
import time
from datetime import datetime
from functools import cache
from pathlib import Path
from statistics import median

from umabot.app.history import STATS
from umabot.telemetry.rundb import play_seconds, read_only_uri

TURNS = 78
QUIET_S = 900.0  # an open career with no new row for this long is a run that died without closing it: idle
ACTIVITY = 20
PROBLEMS = 10
SHORT = {"speed": "Spd", "stamina": "Sta", "power": "Pow", "guts": "Gut", "wit": "Wit", "sp": "SP"}
ROSTER = Path(__file__).resolve().parents[2] / "data" / "roster.json"


def empty_snapshot() -> dict:
    return {
        "career_id": None,
        "mode": "idle",
        "turn": None,
        "date_text": "",
        "goal_text": "",
        "goal_turns_left": None,
        "energy": None,
        "mood": None,
        "stats": {},
        "caps": {},
        "skill_pts": None,
        "songs": None,
        "trainee": None,
        "last_decision": None,
        "activity": [],
        "problems": [],
        "last_career": None,
        "minutes_left": None,
        "rating_estimate": None,
        "stale": False,
        "updated": None,  # time of the newest row of the shown career (the app tells a stopped run from a slow one)
        "play_hours_today": 0.0,  # bot play since local midnight, as the daily cap counts it (rundb.play_seconds)
        "cap_hours": None,  # safety.daily_cap_hours, added by the app (api.live): the snapshot reads only the run DB
    }


def _json(text: str | None) -> dict:
    try:
        v = json.loads(text) if text else {}
    except ValueError:
        return {}
    return v if isinstance(v, dict) else {}


# a watched career's decisions were never carried out: they read as what the bot would have done
_WOULD = (
    ("Trained ", "Would train "),
    ("Rested", "Would rest"),
    ("Recreation", "Would pick recreation"),
    ("Learned ", "Would learn "),
    ("Bought ", "Would buy "),
    ("Event: picked ", "Event: would pick "),
    ("Held the concert", "Would hold the concert"),
    ("Career complete", "Would finish the career"),
    ("Raced", "Would race"),
)


def _would(title: str) -> str:
    for done, would in _WOULD:
        if title.startswith(done):
            return would + title[len(done):]
    return title


def _activity(screen: str, chosen: str) -> tuple[str, str] | None:
    """(icon, title) for a decision worth telling the owner about; None for bookkeeping steps (scan, done, back)."""
    kind, _, arg = chosen.partition(":")
    if kind == "train" and arg:
        return "train", f"Trained {arg.capitalize()}"
    if kind in ("rest", "rest_recreation"):
        return "rest", "Rested"
    if kind == "recreation" or chosen.startswith("recreation_row"):
        return "rest", "Recreation"
    if screen == "lessons" and kind == "lesson" and arg:
        return "lesson", f"Learned {arg}"
    if kind == "skills" and arg:
        return "skill", "Bought " + ", ".join(s.strip() for s in arg.split(",") if s.strip())
    if screen == "event_choice" and kind == "choice":
        return "event", f"Event: picked choice {arg}"
    if kind == "concert":
        return "concert", "Held the concert"
    if kind == "complete_career":
        return "trophy", "Career complete"
    return None


def _race_title(inputs: dict) -> str:
    goal = inputs.get("goal")
    if isinstance(goal, str) and goal.startswith("race:"):
        return "Raced " + goal.split(":")[1]
    return "Raced"


def _why(chosen: str, inputs: dict, candidates: list) -> str:
    """The chosen facility's gains and failure, and its margin over the runner-up."""
    parts: list[str] = []
    fac = chosen.partition(":")[2]
    scan = (inputs.get("scans") or {}).get(fac) if isinstance(inputs.get("scans"), dict) else None
    if isinstance(scan, list) and len(scan) >= 3 and isinstance(scan[2], dict):
        gains = " ".join(f"+{v} {SHORT.get(k, k)}" for k, v in scan[2].items() if isinstance(v, int) and v > 0)
        if gains:
            parts.append(gains)
        if isinstance(scan[0], int):
            parts.append(f"failure {scan[0]}%")
    scored = [c for c in candidates if isinstance(c, dict) and isinstance(c.get("value"), (int, float))]
    mine = next((c for c in scored if c.get("key") == chosen), None)
    others = sorted((c for c in scored if c.get("key") != chosen), key=lambda c: -c["value"])
    if mine and others:
        name = str(others[0]["key"]).partition(":")[2] or str(others[0]["key"])
        parts.append(f"beat {name.capitalize()} by {round(mine['value'] - others[0]['value'])}")
    return " · ".join(parts)


@cache
def _tables():
    from umabot.data.skills import load_catalogue
    from umabot.policy.value.rating import RatingTables

    return RatingTables.load(), load_catalogue()


@cache
def _stars() -> dict[str, int]:
    try:
        return {r["name"]: int(r.get("base_stars") or 3) for r in json.loads(ROSTER.read_text(encoding="utf-8"))}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def rating_estimate(stats: dict, skills: list, trainee: str | None) -> dict | None:
    """Stat score + the unique skill at its starting level + the bought skills' grades (best per group). An estimate:
    aptitude multipliers and fan-milestone unique levels are left out."""
    if set(stats) != set(STATS):
        return None
    try:
        tables, cat = _tables()
        value = tables.stat_score({k: min(int(stats[k]), 2500) for k in STATS})
        stars = _stars().get(trainee or "", 3)
        value += stars * (170 if stars >= 3 else 120)  # sim/career.py unique_score
        best: dict[int, float] = {}
        for name in skills:
            info = cat.buyable(str(name))
            if info is not None:
                best[info.group] = max(best.get(info.group, 0.0), float(info.grade))
        value += int(sum(best.values()))
        return {"value": value, "rank": tables.rank(value)}
    except (OSError, ValueError, KeyError):
        return None


def _snapshot(con: sqlite3.Connection, now: float) -> dict:
    snap = empty_snapshot()
    midnight = datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    snap["play_hours_today"] = round(play_seconds(con, midnight) / 3600.0, 2)
    rows = con.execute(
        "SELECT career_id, note, started FROM careers WHERE ended IS NULL ORDER BY started DESC, rowid DESC LIMIT 20"
    ).fetchall()

    def newest_t(cid: str) -> float | None:
        r = con.execute(
            "SELECT MAX(t) FROM (SELECT MAX(t) t FROM turns WHERE career_id = ? UNION ALL "
            "SELECT MAX(t) FROM memory WHERE career_id = ? UNION ALL SELECT MAX(t) FROM decisions WHERE career_id = ?)",
            (cid, cid, cid),
        ).fetchone()
        return r[0] if r else None

    career = None
    for want in ("run", "shadow"):
        for cid, note, started in rows:
            if (note == "shadow") != (want == "shadow"):
                continue
            t = newest_t(cid) or started
            if now - t > QUIET_S:
                continue
            has_turns = con.execute("SELECT 1 FROM turns WHERE career_id = ? LIMIT 1", (cid,)).fetchone()
            if want == "run" and not has_turns:
                continue
            career = (cid, "playing" if want == "run" else "watching", started)
            snap["updated"] = t
            break
        if career:
            break

    since = 0.0
    if career:
        cid, mode, since = career
        snap["career_id"], snap["mode"] = cid, mode
        mem_row = con.execute(
            "SELECT data_json FROM memory WHERE career_id = ? ORDER BY rowid DESC LIMIT 1", (cid,)
        ).fetchone()
        mem = _json(mem_row[0] if mem_row else None)
        st_row = con.execute(
            "SELECT state_json FROM turns WHERE career_id = ? AND state_json IS NOT NULL ORDER BY rowid DESC LIMIT 1",
            (cid,),
        ).fetchone()
        fallback = mem.get("last_state")
        state: dict = _json(st_row[0]) if st_row else (fallback if isinstance(fallback, dict) else {})
        for k in ("turn", "date_text", "goal_text", "goal_turns_left", "energy", "mood", "skill_pts"):
            if state.get(k) is not None:
                snap[k] = state[k]
        snap["stats"] = state.get("stats") or {}
        snap["caps"] = state.get("caps") or {}
        snap["songs"] = mem.get("songs_learned")
        snap["trainee"] = mem.get("trainee")
        ts = [r[0] for r in con.execute(
            "SELECT t FROM turns WHERE career_id = ? AND phase = 'seen' ORDER BY rowid DESC LIMIT 30", (cid,)
        )]
        gaps = [a - b for a, b in zip(ts, ts[1:], strict=False) if a > b]
        if gaps and isinstance(snap["turn"], int):
            snap["minutes_left"] = round(median(gaps) * (TURNS - snap["turn"]) / 60.0)
        snap["rating_estimate"] = rating_estimate(snap["stats"], list(mem.get("skills_bought") or []), snap["trainee"])

        items: list[dict] = []
        for turn, screen, chosen, inputs_json, cands_json, t in con.execute(
            "SELECT turn, screen, chosen, inputs_json, candidates_json, t FROM decisions WHERE career_id = ? "
            "ORDER BY rowid DESC LIMIT 200",
            (cid,),
        ):
            if screen == "race_list" and chosen == "race":
                inputs = _json(inputs_json)
                icon_title: tuple[str, str] | None = ("race", _race_title(inputs))
            else:
                icon_title = _activity(screen, chosen)
            if icon_title is None:
                continue
            if mode == "watching":
                icon_title = (icon_title[0], _would(icon_title[1]))
            detail = ""
            if chosen.startswith("train:"):
                inputs = _json(inputs_json)
                try:
                    cands = json.loads(cands_json)
                except ValueError:
                    cands = []
                detail = _why(chosen, inputs, cands if isinstance(cands, list) else [])
            if snap["last_decision"] is None:
                snap["last_decision"] = {"turn": turn, "chosen": chosen, "why": detail}
            items.append({"t": t, "icon": icon_title[0], "title": icon_title[1], "detail": detail})
            if len(items) >= ACTIVITY:
                break
    else:
        items = []
        newest = con.execute(  # idle: the Problems tab shows the last real career's pauses, not every run's
            "SELECT started FROM careers WHERE note != 'shadow' ORDER BY started DESC, rowid DESC LIMIT 1"
        ).fetchone()
        since = newest[0] if newest else 0.0

    problems = []
    for t, data_json in con.execute(
        "SELECT t, data_json FROM events WHERE kind = 'pause' AND t >= ? ORDER BY t DESC, rowid DESC LIMIT ?",
        (since, PROBLEMS),
    ):
        data = _json(data_json)
        problems.append({"t": t, "reason": str(data.get("reason") or ""), "frame": data.get("frame")})
    # events picked without being read (choice 1 by default, no pause): shown so they aren't silent (shortcuts audit)
    for t, chosen, inputs_json in con.execute(
        "SELECT t, chosen, inputs_json FROM decisions WHERE layer = 'default' AND screen = 'event_choice' "
        "AND shadow = 0 AND t >= ? ORDER BY t DESC, rowid DESC LIMIT ?",
        (since, PROBLEMS),
    ):
        inputs = _json(inputs_json)
        title = str(inputs.get("title") or "an unread event")
        why = f" ({inputs['why']})" if inputs.get("why") else ""
        n = chosen.split(":", 1)[1] if chosen.startswith("choice:") else chosen  # "choice:1", "choice:last"
        problems.append({"t": t, "reason": f"Event picked without reading it (choice {n}): {title}{why}", "frame": None})
    problems = sorted(problems, key=lambda p: -p["t"])[:PROBLEMS]
    snap["problems"] = problems
    # the last finished career with a read result: newest first, a bounded look (not every career's memory)
    for _cid, ended, mem_json in con.execute(
        "SELECT c.career_id, c.ended, (SELECT m.data_json FROM memory m WHERE m.career_id = c.career_id "
        "ORDER BY m.rowid DESC LIMIT 1) FROM careers c WHERE c.ended IS NOT NULL AND c.note != 'shadow' "
        "ORDER BY c.ended DESC, c.rowid DESC LIMIT 20"
    ):
        mem = _json(mem_json)
        final = mem.get("final")
        if isinstance(final, dict):
            snap["last_career"] = {
                "trainee": mem.get("trainee"),
                "rank": final.get("rank"),
                "rating": final.get("rating"),
                "ended": ended,
            }
            break
    if career:
        items += [{"t": p["t"], "icon": "pause", "title": f"Paused: {p['reason']}", "detail": ""} for p in problems]
        snap["activity"] = sorted(items, key=lambda a: -a["t"])[:ACTIVITY]
    return snap


def live_snapshot(db_path: Path | str, last: dict | None = None, now: float | None = None) -> dict:
    """The Dashboard snapshot (keys in `empty_snapshot`). A missing DB is idle; an unreadable one is `last`, stale."""
    path = Path(db_path)
    now = time.time() if now is None else now
    if not path.exists():
        return empty_snapshot()
    try:
        con = sqlite3.connect(read_only_uri(path), uri=True, timeout=1.0)
        try:
            snap = _snapshot(con, now)
        finally:
            con.close()
    except sqlite3.Error:
        return {**(last or empty_snapshot()), "stale": True}
    return snap
