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

// --- Jalali (Shamsi) helpers. The browser knows the calendar; it just cannot parse it. ---
const jFmt = new Intl.DateTimeFormat("en-u-ca-persian", { year: "numeric", month: "numeric", day: "numeric" });
function jParts(d: Date) {
  const p = jFmt.formatToParts(d);
  const n = (t: string) => parseInt(p.find((x) => x.type === t)!.value, 10);
  return { y: n("year"), m: n("month"), d: n("day") };
}
function fromJalali(y: number, m: number, d: number): Date {
  const x = new Date(y + 621, 2, 18);          // a few days before Nowruz of that year
  for (let i = 0; i < 400; i++, x.setDate(x.getDate() + 1)) {
    const j = jParts(x);
    if (j.y === y && j.m === m && j.d === d) return new Date(x);
  }
  return new Date(NaN);
}

/** Day / month / year dropdowns in the Shamsi calendar. Ignores impossible dates (e.g. 31 Esfand in a short year). */
function JalaliPicker({ value, onChange }: { value: Date; onChange: (d: Date) => void }) {
  const { lang } = useLanguage();
  const j = jParts(value);
  const nf = new Intl.NumberFormat(lang === "fa" ? "fa-IR" : "en", { useGrouping: false });
  const monthName = (m: number) =>
    new Intl.DateTimeFormat(lang === "fa" ? "fa-IR-u-ca-persian" : "en-u-ca-persian", { month: "long" })
      .format(fromJalali(j.y, m, 1));
  const change = (y: number, m: number, d: number) => {
    const r = fromJalali(y, m, d);
    if (!isNaN(r.getTime())) onChange(r);
  };
  const sel = "bg-gray-900 border border-gray-700 rounded px-2 py-1";
  const thisYear = jParts(new Date()).y;
  return (
    <span className="inline-flex gap-1">
      <select className={sel} value={j.d} onChange={(e) => change(j.y, j.m, +e.target.value)}>
        {Array.from({ length: 31 }, (_, i) => i + 1).map((v) => <option key={v} value={v}>{nf.format(v)}</option>)}
      </select>
      <select className={sel} value={j.m} onChange={(e) => change(j.y, +e.target.value, j.d)}>
        {Array.from({ length: 12 }, (_, i) => i + 1).map((v) => <option key={v} value={v}>{monthName(v)}</option>)}
      </select>
      <select className={sel} value={j.y} onChange={(e) => change(+e.target.value, j.m, j.d)}>
        {[thisYear - 2, thisYear - 1, thisYear, thisYear + 1].map((v) => <option key={v} value={v}>{nf.format(v)}</option>)}
      </select>
    </span>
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
  const [from, setFrom] = useState(() => saturdayOf(new Date()));
  const [to, setTo] = useState(() => addDays(saturdayOf(new Date()), 6));
  const [onlyChanged, setOnlyChanged] = useState(false);
  const [days, setDays] = useState<Day[]>([]);
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState<Slot[]>([]);
  const [note, setNote] = useState("");

  const loadWeek = useCallback(() => {
    const n = Math.round((to.getTime() - from.getTime()) / 86400000) + 1;
    if (n < 1) { setDays([]); setMsg(t("The end date is before the start date.")); return Promise.resolve(); }
    if (n > 400) { setDays([]); setMsg(t("Pick a shorter range (up to 400 days).")); return Promise.resolve(); }
    setMsg("");
    return call(`/week?start=${iso(from)}&days=${n}`).then((j) => setDays(j.days)).catch((e) => setMsg(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [from, to]);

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
        <h2 className="text-lg font-semibold mb-1">{t("Day by day")}</h2>
        <p className="text-gray-500 text-sm mb-3">
          {t("Pick any dates, past ones too. Change a single day, or tick the box to see only the days you changed.")}
        </p>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2 mb-3">
          <button className={btn} onClick={() => { const f = saturdayOf(new Date()); setFrom(f); setTo(addDays(f, 6)); }}>
            {t("This week")}
          </button>
          <button className={btn} onClick={() => { setFrom(addDays(from, -7)); setTo(addDays(to, -7)); }}>‹ {t("Previous week")}</button>
          <button className={btn} onClick={() => { setFrom(addDays(from, 7)); setTo(addDays(to, 7)); }}>{t("Next week")} ›</button>
        </div>
        <div className="flex flex-wrap items-center gap-2 mb-3">
          <span className="text-sm text-gray-400">{t("From")}</span>
          <JalaliPicker value={from} onChange={setFrom} />
          <span className="text-sm text-gray-400">{t("To")}</span>
          <JalaliPicker value={to} onChange={setTo} />
          <label className="flex items-center gap-2 text-sm text-gray-300 ms-2">
            <input type="checkbox" checked={onlyChanged} onChange={(e) => setOnlyChanged(e.target.checked)} />
            {t("Only changed days")}
          </label>
        </div>
        <div className="divide-y divide-gray-800 border border-gray-800 rounded-lg">
          {days.filter((d) => !onlyChanged || d.source === "exception").map((d) => (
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
          {onlyChanged && !days.some((d) => d.source === "exception") &&
            <p className="p-3 text-sm text-gray-500">{t("No changes in this period.")}</p>}
        </div>
      </section>
    </div>
  );
}
