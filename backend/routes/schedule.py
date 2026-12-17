"""Clinic working hours: a weekly routine plus per-date exceptions.

Each signed-in doctor manages their own schedule.

GET    /api/schedule/routine           the weekly routine
PUT    /api/schedule/routine           replace the whole routine
GET    /api/schedule/week?start=DATE[&days=N]   what applies on N days (default 7) from DATE
PUT    /api/schedule/exceptions/DATE   override one date (empty slots = off that day)
DELETE /api/schedule/exceptions/DATE   go back to the routine for that date

An exception replaces that day's routine completely. Past dates may be edited,
so a doctor can correct what really happened after the fact.
"""

import json
import re
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from backend import db
from backend.routes.auth import require_user

router = APIRouter(prefix="/schedule")

_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
MAX_NOTE = 200
MAX_DAYS = 400   # the page can show a long range, e.g. "since the start of the year"


class Slot(BaseModel):
    start: str
    end: str


class RoutineSlot(Slot):
    weekday: int


class RoutineBody(BaseModel):
    slots: list[RoutineSlot]


class ExceptionBody(BaseModel):
    slots: list[Slot]
    note: str = ""


def check_slots(slots: list[Slot]) -> list[dict]:
    """Validate one day's blocks; return them sorted. Raises ValueError."""
    out = []
    for s in slots:
        if not (_TIME.match(s.start) and _TIME.match(s.end)):
            raise ValueError("Times must look like 13:00.")
        if s.start >= s.end:
            raise ValueError(f"{s.start}–{s.end}: the end must be after the start.")
        out.append({"start": s.start, "end": s.end})
    out.sort(key=lambda s: s["start"])
    for a, b in zip(out, out[1:]):
        if b["start"] < a["end"]:
            raise ValueError(f"{a['start']}–{a['end']} overlaps {b['start']}–{b['end']}.")
    return out


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise HTTPException(422, "Date must look like 2026-12-17.")


def get_routine(con, user: str) -> list[dict]:
    rows = con.execute(
        "SELECT weekday, start, end FROM schedule_routine WHERE username=?"
        " ORDER BY weekday, start", (user,)).fetchall()
    return [dict(r) for r in rows]


def get_week(con, user: str, first: date, days: int = 7) -> list[dict]:
    """One entry per day: the slots that apply, and where they came from."""
    routine = get_routine(con, user)
    last = first + timedelta(days=days - 1)
    exc = {r["date"]: r for r in con.execute(
        "SELECT date, slots, note FROM schedule_exceptions"
        " WHERE username=? AND date BETWEEN ? AND ?",
        (user, first.isoformat(), last.isoformat())).fetchall()}
    out = []
    for i in range(days):
        d = first + timedelta(days=i)
        iso = d.isoformat()
        if iso in exc:
            out.append({"date": iso, "weekday": d.weekday(), "source": "exception",
                        "note": exc[iso]["note"], "slots": json.loads(exc[iso]["slots"])})
        else:
            out.append({"date": iso, "weekday": d.weekday(), "source": "routine", "note": "",
                        "slots": [{"start": r["start"], "end": r["end"]}
                                  for r in routine if r["weekday"] == d.weekday()]})
    return out


@router.get("/routine")
def read_routine(user: str = Depends(require_user)):
    con = db.connect()
    try:
        return {"slots": get_routine(con, user)}
    finally:
        con.close()


@router.put("/routine")
def save_routine(body: RoutineBody, user: str = Depends(require_user)):
    by_day: dict[int, list[Slot]] = {}
    for s in body.slots:
        if not 0 <= s.weekday <= 6:
            raise HTTPException(422, "Weekday must be 0-6.")
        by_day.setdefault(s.weekday, []).append(s)
    rows = []
    try:
        for wd, slots in by_day.items():
            rows += [(user, wd, s["start"], s["end"]) for s in check_slots(slots)]
    except ValueError as e:
        raise HTTPException(422, str(e))
    con = db.connect()
    try:
        con.execute("BEGIN")
        con.execute("DELETE FROM schedule_routine WHERE username=?", (user,))
        con.executemany("INSERT INTO schedule_routine VALUES (?,?,?,?)", rows)
        con.execute("COMMIT")
        return {"slots": get_routine(con, user)}
    finally:
        con.close()


@router.get("/week")
def read_week(start: str = Query(...), days: int = Query(7, ge=1, le=MAX_DAYS),
              user: str = Depends(require_user)):
    first = _parse_date(start)
    con = db.connect()
    try:
        return {"days": get_week(con, user, first, days)}
    finally:
        con.close()


@router.put("/exceptions/{day}")
def save_exception(day: str, body: ExceptionBody, user: str = Depends(require_user)):
    d = _parse_date(day)
    try:
        slots = check_slots(body.slots)
    except ValueError as e:
        raise HTTPException(422, str(e))
    con = db.connect()
    try:
        con.execute(
            "INSERT INTO schedule_exceptions (username, date, slots, note) VALUES (?,?,?,?)"
            " ON CONFLICT(username, date) DO UPDATE SET slots=excluded.slots, note=excluded.note",
            (user, d.isoformat(), json.dumps(slots), body.note.strip()[:MAX_NOTE]))
        return get_week(con, user, d, 1)[0]
    finally:
        con.close()


@router.delete("/exceptions/{day}")
def clear_exception(day: str, user: str = Depends(require_user)):
    d = _parse_date(day)
    con = db.connect()
    try:
        con.execute("DELETE FROM schedule_exceptions WHERE username=? AND date=?",
                    (user, d.isoformat()))
        return get_week(con, user, d, 1)[0]
    finally:
        con.close()
