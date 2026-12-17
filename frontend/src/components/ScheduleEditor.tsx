"use client";

/**
 * A doctor's clinic hours: a weekly routine, plus one-day overrides for any
 * week (past ones too). An override replaces that day's routine entirely;
 * "Not in clinic" is just an override with no hours. Jalali dates, week starts
 * Saturday. Storage is Gregorian ISO dates; only the display is Jalali.
 */

import { useCallback, useEffect, useState } from "react";
import { useLanguage } from "@/lib/i18n";

const API = process.env.NEXT_PUBLIC_API_URL || "";

type Slot = { start: string; end: string };
type RoutineSlot = Slot & { weekday: number };
type Day = { date: string; weekday: number; source: "routine" | "exception"; note: string; slots: Slot[] };

// Weekday numbers are Monday=0 .. Sunday=6 (the server's). Shown Saturday-first.
const ORDER = [5, 6, 0, 1, 2, 3, 4];
const NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

const iso = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const fromIso = (s: string) => new Date(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10));
const addDays = (d: Date, n: number) => { const r = new Date(d); r.setDate(r.getDate() + n); return r; };
const saturdayOf = (d: Date) => addDays(d, -((d.getDay() + 1) % 7));

async function call(path: string, method = "GET", body?: unknown) {
  const r = await fetch(`${API}/api/schedule${path}`, {
    method, credentials: "include", cache: "no-store",
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) {
    const j = await r.json().catch(() => ({}));
    throw new Error(typeof j.detail === "string" ? j.detail : `Error ${r.status}`);
  }
  return r.json();
}

function SlotsEditor({ slots, onChange }: { slots: Slot[]; onChange: (s: Slot[]) => void }) {
  const { t } = useLanguage();
  const set = (i: number, k: keyof Slot, v: string) =>
    onChange(slots.map((s, j) => (j === i ? { ...s, [k]: v } : s)));
  return (
    <div className="flex flex-col gap-2" dir="ltr">
      {slots.map((s, i) => (
        <div key={i} className="flex items-center gap-2">
          <input type="time" value={s.start} onChange={(e) => set(i, "start", e.target.value)}
                 className="bg-gray-900 border border-gray-700 rounded px-2 py-1" />
          <span className="text-gray-500">–</span>
          <input type="time" value={s.end} onChange={(e) => set(i, "end", e.target.value)}
                 className="bg-gray-900 border border-gray-700 rounded px-2 py-1" />
          <button onClick={() => onChange(slots.filter((_, j) => j !== i))}
                  className="text-gray-500 hover:text-red-400 px-2" aria-label={t("Remove")}>✕</button>
        </div>
      ))}
      <button onClick={() => onChange([...slots, { start: "13:00", end: "15:00" }])}
              className="self-start text-sm text-blue-400 hover:text-blue-300">
        {t("+ Add hours")}
      </button>
    </div>
  );
}

const btn = "text-sm px-3 py-1.5 rounded-lg border border-gray-700 text-gray-300 hover:text-white hover:border-gray-500";

export default function ScheduleEditor() {
  const { t, lang } = useLanguage();
  const fmt = (dateIso: string) =>
    new Intl.DateTimeFormat(lang === "fa" ? "fa-IR-u-ca-persian" : "en-GB",
      { day: "numeric", month: "long", year: "numeric" }).format(fromIso(dateIso));

  const [routine, setRoutine] = useState<RoutineSlot[]>([]);
  const [msg, setMsg] = useState("");
  const [weekStart, setWeekStart] = useState(() => saturdayOf(new Date()));
  const [days, setDays] = useState<Day[]>([]);
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState<Slot[]>([]);
  const [note, setNote] = useState("");

  const loadWeek = useCallback(() =>
    call(`/week?start=${iso(weekStart)}`).then((j) => setDays(j.days)).catch((e) => setMsg(e.message)),
  [weekStart]);

  useEffect(() => { call("/routine").then((j) => setRoutine(j.slots)).catch((e) => setMsg(e.message)); }, []);
  useEffect(() => { setEditing(null); loadWeek(); }, [loadWeek]);

  const saveRoutine = async () => {
    try {
      const j = await call("/routine", "PUT", { slots: routine });
      setRoutine(j.slots); setMsg(t("Saved")); loadWeek();
    } catch (e) { setMsg((e as Error).message); }
  };

  const saveDay = async (d: string, slots: Slot[]) => {
    try { await call(`/exceptions/${d}`, "PUT", { slots, note }); setEditing(null); setMsg(""); loadWeek(); }
    catch (e) { setMsg((e as Error).message); }
  };
  const revertDay = async (d: string) => {
    try { await call(`/exceptions/${d}`, "DELETE"); setEditing(null); setMsg(""); loadWeek(); }
    catch (e) { setMsg((e as Error).message); }
  };

  const today = iso(new Date());

  return (
    <div className="flex flex-col gap-8">
      {msg && <p className="text-sm text-amber-400">{msg}</p>}

      <section>
        <h2 className="text-lg font-semibold mb-1">{t("Weekly routine")}</h2>
        <p className="text-gray-500 text-sm mb-3">{t("Your usual hours, repeated every week.")}</p>
        <div className="divide-y divide-gray-800 border border-gray-800 rounded-lg">
          {ORDER.map((wd) => (
            <div key={wd} className="flex flex-wrap gap-4 p-3 items-start">
              <div className="w-28 pt-1">{t(NAMES[wd])}</div>
              <SlotsEditor
                slots={routine.filter((r) => r.weekday === wd)}
                onChange={(s) => setRoutine([...routine.filter((r) => r.weekday !== wd),
                                             ...s.map((x) => ({ ...x, weekday: wd }))])} />
            </div>
          ))}
        </div>
        <button onClick={saveRoutine} className={`${btn} mt-3 bg-blue-600 border-blue-600 text-white`}>
          {t("Save routine")}
        </button>
      </section>

      <section>
        <h2 className="text-lg font-semibold mb-1">{t("Week by week")}</h2>
        <p className="text-gray-500 text-sm mb-3">
          {t("Change a single day, in any week, including past ones. The routine stays the same.")}
        </p>
        <div className="flex items-center gap-2 mb-3" dir="ltr">
          <button className={btn} onClick={() => setWeekStart(addDays(weekStart, -7))}>‹</button>
          <button className={btn} onClick={() => setWeekStart(saturdayOf(new Date()))}>{t("This week")}</button>
          <button className={btn} onClick={() => setWeekStart(addDays(weekStart, 7))}>›</button>
        </div>
        <div className="divide-y divide-gray-800 border border-gray-800 rounded-lg">
          {days.map((d) => (
            <div key={d.date} className={`p-3 ${d.date === today ? "bg-gray-900" : ""}`}>
              <div className="flex flex-wrap items-center gap-3">
                <div className="w-28">{t(NAMES[d.weekday])}</div>
                <div className="text-gray-400 text-sm w-40">{fmt(d.date)}</div>
                <div className="flex-1 text-sm" dir="ltr">
                  {d.slots.length
                    ? d.slots.map((s) => `${s.start}–${s.end}`).join(" ، ")
                    : <span className="text-gray-600">{t("Not in clinic")}</span>}
                </div>
                {d.source === "exception" && (
                  <span className="text-xs px-2 py-0.5 rounded bg-amber-900/40 text-amber-300">
                    {t("Changed")}{d.note ? `: ${d.note}` : ""}
                  </span>
                )}
                {editing !== d.date && (
                  <button className={btn} onClick={() => { setEditing(d.date); setDraft(d.slots); setNote(d.note); }}>
                    {t("Edit")}
                  </button>
                )}
              </div>
              {editing === d.date && (
                <div className="mt-3 flex flex-col gap-3 ps-2">
                  <SlotsEditor slots={draft} onChange={setDraft} />
                  <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={200}
                         placeholder={t("Note (optional)")}
                         className="bg-gray-900 border border-gray-700 rounded px-2 py-1 text-sm max-w-sm" />
                  <div className="flex flex-wrap gap-2">
                    <button className={`${btn} bg-blue-600 border-blue-600 text-white`}
                            onClick={() => saveDay(d.date, draft)}>{t("Save this day")}</button>
                    <button className={btn} onClick={() => saveDay(d.date, [])}>{t("Not in clinic this day")}</button>
                    {d.source === "exception" &&
                      <button className={btn} onClick={() => revertDay(d.date)}>{t("Back to routine")}</button>}
                    <button className={btn} onClick={() => setEditing(null)}>{t("Cancel")}</button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
