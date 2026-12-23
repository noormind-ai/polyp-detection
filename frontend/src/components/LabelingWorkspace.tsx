"use client";

/**
 * Labeling workspace for ONE recorded procedure: step 2 of
 * documents/polyp-labeling-plan.md.
 *
 * Flow: the model's candidate polyps (boxes above a threshold you can change,
 * linked across frames) are listed by score. Click one: the video jumps there.
 * Watch forward to see whether the doctor removes it, then mark it a valid
 * polyp or a false alarm. For a valid one, find the frame it first appears:
 * let the optical-flow tracker follow it back, step frame by frame yourself,
 * or both. Everything saves to labels.json next to the batch output.
 *
 * The video is the original full-size recording, streamed. Frame numbers come
 * from the model run's own per-frame timestamps (the file has a variable frame
 * rate), and every frame shows the model's boxes, including the low-score ones
 * the live app hid.
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useLanguage } from "@/lib/i18n";
import {
  coveringPolyp, fmtTime, frameAt, groupCandidates, mergeTrack, modelFirstFire,
  polypBoxAt, polypSpan, seekTime,
  type Candidate, type Labels, type ModelBox, type Polyp, type TrackPoint, type XYXY,
} from "@/lib/labeling";

const API = process.env.NEXT_PUBLIC_API_URL || "";

interface Detections {
  t_ms: number[]; boxes: ModelBox[][];
  rect: { x: number; y: number; w: number; h: number } | null;
  frame_w: number | null; frame_h: number | null;
  live_threshold: number | null; score_floor: number | null;
}

type Sel = { kind: "cand"; key: string } | { kind: "polyp"; id: string } | null;
type Tab = "review" | "valid" | "fp";

const COLORS = {
  above: "#facc15",     // model box at/above threshold
  below: "#94a3b8",     // model box below threshold
  track: "#22d3ee",     // tracker box
  first: "#4ade80",     // first-visible box
  drawn: "#f472b6",     // box you are drawing
};

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`${API}/api/labeling${path}`, { credentials: "include", cache: "no-store", ...init });
  if (!r.ok) {
    const j = await r.json().catch(() => ({}));
    throw new Error(typeof j.detail === "string" ? j.detail : `Error ${r.status}`);
  }
  return r.json();
}

const newId = () => Math.random().toString(16).slice(2, 10);

export default function LabelingWorkspace({ batch, rec, caseId }: { batch: string; rec: string; caseId: string }) {
  const { t } = useLanguage();
  const base = `/${batch}/${rec}`;

  const [det, setDet] = useState<Detections | null>(null);
  const [labels, setLabels] = useState<Labels | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [thr, setThr] = useState(0.3);
  const [frame, setFrame] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [rate, setRate] = useState(1);
  const [sel, setSel] = useState<Sel>(null);
  const [tab, setTab] = useState<Tab>("review");
  const [showLow, setShowLow] = useState(true);
  const [modelView, setModelView] = useState(false);
  const [fit, setFit] = useState(true);
  const [drawMode, setDrawMode] = useState(false);
  const [drawn, setDrawn] = useState<{ frame: number; box: XYXY } | null>(null);
  const [tracking, setTracking] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [saveState, setSaveState] = useState<"saved" | "saving" | "error" | null>(null);

  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const wrapRef = useRef<HTMLDivElement>(null);
  const dirty = useRef(false);
  const dragStart = useRef<[number, number] | null>(null);
  const [dragBox, setDragBox] = useState<XYXY | null>(null);

  // ---- load --------------------------------------------------------------
  useEffect(() => {
    let off = false;
    Promise.all([api<Detections>(`${base}/detections`), api<Labels>(`${base}/labels`)])
      .then(([d, l]) => {
        if (off) return;
        setDet(d);
        setLabels({ ...l, polyps: l.polyps || [] });
        const saved = Number(localStorage.getItem("labeling_thr"));
        setThr(saved > 0 && saved < 1 ? saved : d.live_threshold ?? 0.3);
      })
      .catch(e => !off && setErr(e.message));
    return () => { off = true; };
  }, [base]);

  useEffect(() => { localStorage.setItem("labeling_thr", String(thr)); }, [thr]);

  // ---- save after every change (debounced) --------------------------------
  useEffect(() => {
    if (!labels || !dirty.current) return;
    setSaveState("saving");
    const h = setTimeout(() => {
      api(`${base}/labels`, { method: "PUT", headers: { "Content-Type": "application/json" },
                              body: JSON.stringify({ polyps: labels.polyps }) })
        .then(() => { dirty.current = false; setSaveState("saved"); })
        .catch(() => setSaveState("error"));
    }, 400);
    return () => clearTimeout(h);
  }, [labels, base]);

  const updatePolyps = useCallback((fn: (ps: Polyp[]) => Polyp[]) => {
    dirty.current = true;
    setLabels(l => l ? { ...l, polyps: fn(l.polyps) } : l);
  }, []);
  const updatePolyp = useCallback((id: string, patch: Partial<Polyp>) =>
    updatePolyps(ps => ps.map(p => p.id === id ? { ...p, ...patch } : p)), [updatePolyps]);

  // ---- derived -----------------------------------------------------------
  const n = det?.t_ms.length ?? 0;
  const polyps = labels?.polyps ?? [];
  const candidates = useMemo(() => det ? groupCandidates(det.boxes, thr) : [], [det, thr]);
  const toReview = useMemo(() => candidates.filter(c => !coveringPolyp(c, polyps)), [candidates, polyps]);
  const valid = polyps.filter(p => p.status === "valid");
  const fps = polyps.filter(p => p.status === "fp");
  const selCand = sel?.kind === "cand" ? candidates.find(c => c.key === sel.key) ?? null : null;
  const selPolyp = sel?.kind === "polyp" ? polyps.find(p => p.id === sel.id) ?? null : null;
  const tAt = useCallback((i: number) => det?.t_ms[Math.max(0, Math.min(n - 1, i))] ?? 0, [det, n]);

  // ---- video <-> frame ---------------------------------------------------
  const seek = useCallback((i: number) => {
    const v = videoRef.current;
    if (!det || !v) return;
    i = Math.max(0, Math.min(n - 1, i));
    v.currentTime = seekTime(det.t_ms, i);
    setFrame(i);
  }, [det, n]);

  const pauseAt = useCallback((i: number) => { videoRef.current?.pause(); seek(i); }, [seek]);

  useEffect(() => {
    const v = videoRef.current as (HTMLVideoElement & {
      requestVideoFrameCallback?: (cb: (now: number, m: { mediaTime: number }) => void) => number;
      cancelVideoFrameCallback?: (h: number) => void;
    }) | null;
    if (!v || !det) return;
    // requestVideoFrameCallback reports the exact timestamp of the frame on
    // screen; timeupdate (the fallback) is coarser.
    let h = 0;
    const onFrame = (_: number, m: { mediaTime: number }) => {
      setFrame(frameAt(det.t_ms, m.mediaTime * 1000));
      h = v.requestVideoFrameCallback!(onFrame);
    };
    const onTime = () => setFrame(frameAt(det.t_ms, v.currentTime * 1000));
    if (v.requestVideoFrameCallback) h = v.requestVideoFrameCallback(onFrame);
    else v.addEventListener("timeupdate", onTime);
    const onPlay = () => setPlaying(true), onPause = () => setPlaying(false);
    v.addEventListener("play", onPlay);
    v.addEventListener("pause", onPause);
    return () => {
      if (v.cancelVideoFrameCallback && h) v.cancelVideoFrameCallback(h);
      v.removeEventListener("timeupdate", onTime);
      v.removeEventListener("play", onPlay);
      v.removeEventListener("pause", onPause);
    };
  }, [det]);

  useEffect(() => { if (videoRef.current) videoRef.current.playbackRate = rate; }, [rate]);

  const togglePlay = useCallback(() => {
    const v = videoRef.current;
    if (!v) return;
    if (v.paused) { setModelView(false); void v.play(); } else v.pause();
  }, []);

  // ---- which box to use at this frame -------------------------------------
  /** The best box for "the selected polyp" on the current frame: one you drew
   *  here, else the polyp's own known box, else the model box that overlaps the
   *  candidate, else the top model box. */
  const boxHere = useCallback((): XYXY | null => {
    if (drawn && drawn.frame === frame) return drawn.box;
    if (selPolyp) {
      const b = polypBoxAt(selPolyp, frame);
      if (b) return b;
    }
    const here = det?.boxes[frame] ?? [];
    const ref = selPolyp?.candidate?.box ?? selCand?.box ?? null;
    const near = ref ? here.filter(b => {
      const ix = Math.min(ref[2], b[2]) - Math.max(ref[0], b[0]);
      const iy = Math.min(ref[3], b[3]) - Math.max(ref[1], b[1]);
      return ix > 0 && iy > 0;
    }) : [];
    const pick = (near.length ? near : (ref ? [] : here)).slice().sort((a, b) => b[4] - a[4])[0];
    return pick ? [pick[0], pick[1], pick[2], pick[3]] : null;
  }, [drawn, frame, selPolyp, selCand, det]);

  // ---- actions -----------------------------------------------------------
  const decide = useCallback((c: Candidate, status: Polyp["status"]) => {
    const { key: _k, ...rest } = c;
    const p: Polyp = { id: newId(), source: "model", status, created_at: Date.now() / 1000,
                       candidate: { ...rest, thr } };
    updatePolyps(ps => [...ps, p]);
    setSel(status === "valid" ? { kind: "polyp", id: p.id } : null);
    if (status === "valid") { setTab("valid"); setMsg(t("Now find where it first appears: Track back, or step back with ←.")); }
    else setMsg(null);
  }, [thr, updatePolyps, t]);

  const addManual = useCallback(() => {
    const p: Polyp = { id: newId(), source: "manual", status: "valid", created_at: Date.now() / 1000,
                       anchor_frame: frame };
    updatePolyps(ps => [...ps, p]);
    setSel({ kind: "polyp", id: p.id });
    setTab("valid");
    videoRef.current?.pause();
    setDrawMode(true);
    setMsg(t("Draw a box around the polyp, then Track back."));
  }, [frame, updatePolyps, t]);

  const trackBack = useCallback(async () => {
    if (!selPolyp) return;
    const box = boxHere();
    if (!box) { setDrawMode(true); setMsg(t("No box on this frame. Draw one around the polyp first (D).")); return; }
    videoRef.current?.pause();
    setTracking(true);
    setMsg(t("Tracking back…"));
    try {
      const from = frame;
      const r = await api<{ track: TrackPoint[]; stopped: string }>(
        `${base}/propagate`,
        { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ frame: from, box, direction: -1 }) });
      const seed: TrackPoint = { i: from, box, how: "seed" };
      const points = mergeTrack(selPolyp.track?.points, from, [seed, ...r.track]);
      updatePolyp(selPolyp.id, { track: { from, stopped: r.stopped, points } });
      setDrawn(null);
      setDrawMode(false);
      const first = r.track.length ? r.track[r.track.length - 1].i : from;
      const why = r.stopped === "lost" ? t("it lost the polyp there")
        : r.stopped === "limit" ? t("it reached the 900-frame limit; track back again from there")
        : t("it reached the start of the video");
      setMsg(t("Tracker followed it back {k} frames to frame {f} ({s} s earlier): {why}. Check it, then set first visible.",
               { k: from - first, f: first, s: ((tAt(from) - tAt(first)) / 1000).toFixed(1), why }));
      seek(first);
    } catch (e) {
      setMsg((e as Error).message);
    } finally {
      setTracking(false);
    }
  }, [selPolyp, boxHere, frame, base, updatePolyp, seek, tAt, t]);

  const setFirstVisible = useCallback(() => {
    if (!selPolyp) return;
    const box = boxHere();
    updatePolyp(selPolyp.id, { first_visible: { frame, box } });
    setDrawn(null);
    setMsg(box ? t("First visible set to frame {f}.", { f: frame })
               : t("First visible set to frame {f}, without a box. Draw one (D) and set it again to add the box.", { f: frame }));
  }, [selPolyp, boxHere, frame, updatePolyp, t]);

  // ---- keyboard ----------------------------------------------------------
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (el && ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName)) return;
      const step = e.shiftKey ? 15 : 1;
      if (e.key === " ") { e.preventDefault(); togglePlay(); }
      else if (e.key === "ArrowRight") { e.preventDefault(); pauseAt(frame + step); }
      else if (e.key === "ArrowLeft") { e.preventDefault(); pauseAt(frame - step); }
      else if (e.key === "d" || e.key === "D") { videoRef.current?.pause(); setDrawMode(m => !m); }
      else if ((e.key === "v" || e.key === "V") && selCand) decide(selCand, "valid");
      else if ((e.key === "x" || e.key === "X") && selCand) decide(selCand, "fp");
      else if ((e.key === "b" || e.key === "B") && selPolyp?.status === "valid") void trackBack();
      else if ((e.key === "f" || e.key === "F") && selPolyp?.status === "valid") setFirstVisible();
      else if (e.key === "Escape") { setDrawMode(false); setDrawn(null); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [frame, togglePlay, pauseAt, selCand, selPolyp, decide, trackBack, setFirstVisible]);

  // ---- overlay drawing ----------------------------------------------------
  // Redraw when the video box is resized (window, 100% toggle).
  const [size, setSize] = useState(0);
  useEffect(() => {
    const el = wrapRef.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setSize(x => x + 1));
    ro.observe(el);
    return () => ro.disconnect();
  }, [det, labels]);

  const geom = useCallback(() => {
    const v = videoRef.current, c = canvasRef.current;
    if (!v || !c || !det?.rect) return null;
    const fw = det.frame_w || v.videoWidth || 1920, fh = det.frame_h || v.videoHeight || 1080;
    const s = c.clientWidth / fw;
    return { s, rect: det.rect, fw, fh };
  }, [det]);

  const toCrop = useCallback((ev: React.PointerEvent): [number, number] | null => {
    const g = geom(), c = canvasRef.current;
    if (!g || !c) return null;
    const r = c.getBoundingClientRect();
    const x = (ev.clientX - r.left) / g.s - g.rect.x, y = (ev.clientY - r.top) / g.s - g.rect.y;
    return [Math.max(0, Math.min(g.rect.w, x)), Math.max(0, Math.min(g.rect.h, y))];
  }, [geom]);

  useEffect(() => {
    const c = canvasRef.current, g = geom();
    if (!c || !g || !det) return;
    const dpr = window.devicePixelRatio || 1;
    c.width = c.clientWidth * dpr;
    c.height = c.clientHeight * dpr;
    const ctx = c.getContext("2d")!;
    ctx.setTransform(dpr * g.s, 0, 0, dpr * g.s, dpr * g.s * g.rect.x, dpr * g.s * g.rect.y);
    ctx.clearRect(-g.rect.x, -g.rect.y, g.fw, g.fh);
    const lw = 1 / g.s;
    const box = (b: ArrayLike<number>, color: string, width: number, dash: number[] = [], label?: string) => {
      ctx.strokeStyle = color;
      ctx.lineWidth = width * lw;
      ctx.setLineDash(dash.map(d => d * lw));
      ctx.strokeRect(b[0], b[1], b[2] - b[0], b[3] - b[1]);
      if (label) {
        ctx.setLineDash([]);
        ctx.font = `${14 * lw}px sans-serif`;
        const w = ctx.measureText(label).width + 6 * lw;
        ctx.fillStyle = color;
        ctx.fillRect(b[0], b[1] - 18 * lw, w, 18 * lw);
        ctx.fillStyle = "#000";
        ctx.fillText(label, b[0] + 3 * lw, b[1] - 4 * lw);
      }
    };
    // Picture-area outline, faint: what the model was given.
    box([0, 0, g.rect.w, g.rect.h], "rgba(255,255,255,0.15)", 1);
    for (const b of det.boxes[frame] ?? []) {
      const above = b[4] >= thr;
      if (!above && !showLow) continue;
      box(b, above ? COLORS.above : COLORS.below, above ? 2.5 : 1.5, above ? [] : [6, 4], b[4].toFixed(2));
    }
    for (const p of polyps) {
      if (p.status !== "valid") continue;
      const isSel = selPolyp?.id === p.id;
      const tp = p.track?.points.find(q => q.i === frame);
      if (tp) box(tp.box, COLORS.track, isSel ? 3 : 1.5, tp.how === "hold" ? [6, 4] : [],
                  isSel ? (tp.how === "hold" ? t("tracked (guess)") : t("tracked")) : undefined);
      if (p.first_visible?.frame === frame && p.first_visible.box)
        box(p.first_visible.box, COLORS.first, 3, [], t("first visible"));
    }
    if (drawn && drawn.frame === frame) box(drawn.box, COLORS.drawn, 2.5, [4, 3]);
    if (dragBox) box(dragBox, COLORS.drawn, 2.5, [4, 3]);
  }, [det, frame, thr, showLow, polyps, selPolyp, drawn, dragBox, geom, size, t]);


  const onPointerDown = (e: React.PointerEvent) => {
    if (!drawMode) return;
    const p = toCrop(e);
    if (!p) return;
    (e.target as HTMLElement).setPointerCapture(e.pointerId);
    dragStart.current = p;
    setDragBox([p[0], p[1], p[0], p[1]]);
  };
  const onPointerMove = (e: React.PointerEvent) => {
    if (!dragStart.current) return;
    const p = toCrop(e);
    if (!p) return;
    const [a, b] = dragStart.current;
    setDragBox([Math.min(a, p[0]), Math.min(b, p[1]), Math.max(a, p[0]), Math.max(b, p[1])]);
  };
  const onPointerUp = () => {
    if (dragBox && dragBox[2] - dragBox[0] > 8 && dragBox[3] - dragBox[1] > 8) {
      setDrawn({ frame, box: dragBox.map(v => Math.round(v)) as XYXY });
      setDrawMode(false);
    }
    dragStart.current = null;
    setDragBox(null);
  };

  // ---- render ------------------------------------------------------------
  if (err) return <p className="text-red-400 py-6">{err}</p>;
  if (!det || !labels) return <p className="text-gray-500 py-6">…</p>;
  if (!n) return <p className="text-gray-500 py-6">{t("The model run for this video is not finished yet.")}</p>;

  const here = det.boxes[frame] ?? [];
  const top = here.reduce((m, b) => Math.max(m, b[4]), 0);
  const fw = det.frame_w || 1920, fh = det.frame_h || 1080;
  const rect = det.rect;

  return (
    <div className="flex flex-col xl:flex-row gap-4">
      {/* ----- video + timeline ----- */}
      <div className="flex-1 min-w-0 space-y-2">
        <div className={fit ? "" : "overflow-auto max-h-[80vh]"}>
          <div ref={wrapRef} className="relative bg-black select-none"
               style={fit ? { aspectRatio: `${fw} / ${fh}`, width: "100%" } : { width: fw, height: fh }}>
            <video ref={videoRef} src={`${API}/api/recordings/${caseId}/${rec}/video`}
                   preload="auto" playsInline className="absolute inset-0 w-full h-full" />
            {modelView && !playing && rect && (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={`${API}/api/labeling${base}/frame/${frame}`} alt=""
                   className="absolute"
                   style={{ left: `${(100 * rect.x) / fw}%`, top: `${(100 * rect.y) / fh}%`,
                            width: `${(100 * rect.w) / fw}%`, height: `${(100 * rect.h) / fh}%` }} />
            )}
            <canvas ref={canvasRef} className={`absolute inset-0 w-full h-full ${drawMode ? "cursor-crosshair" : ""}`}
                    onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={onPointerUp}
                    onClick={() => { if (!drawMode) togglePlay(); }} />
            {drawMode && (
              <div className="absolute top-2 left-1/2 -translate-x-1/2 px-3 py-1 rounded bg-pink-600 text-white text-sm">
                {t("Drag a box around the polyp (Esc to cancel)")}
              </div>
            )}
          </div>
        </div>

        {/* controls */}
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <Btn onClick={() => pauseAt(frame - 15)} title="Shift+←">−15</Btn>
          <Btn onClick={() => pauseAt(frame - 1)} title="←">◀ 1</Btn>
          <Btn onClick={togglePlay} title={t("Space")} strong>{playing ? "❚❚" : "▶"}</Btn>
          <Btn onClick={() => pauseAt(frame + 1)} title="→">1 ▶</Btn>
          <Btn onClick={() => pauseAt(frame + 15)} title="Shift+→">+15</Btn>
          <select value={rate} onChange={e => setRate(Number(e.target.value))}
                  className="bg-gray-900 border border-gray-700 rounded px-2 py-1">
            {[0.25, 0.5, 1, 1.5, 2, 4].map(r => <option key={r} value={r}>{r}×</option>)}
          </select>
          <span className="font-mono text-gray-300 tabular-nums">
            {t("frame")} {frame} / {n - 1} · {fmtTime(tAt(frame))}
          </span>
          <span className="font-mono tabular-nums" style={{ color: top >= thr ? COLORS.above : "#94a3b8" }}>
            {t("top score")} {top.toFixed(2)} · {here.length} {t("boxes")}
          </span>
          <span className="flex-1" />
          <Toggle on={drawMode} onClick={() => { videoRef.current?.pause(); setDrawMode(m => !m); }} title="D">{t("Draw box")}</Toggle>
          <Toggle on={showLow} onClick={() => setShowLow(s => !s)}>{t("Low scores")}</Toggle>
          <Toggle on={modelView} onClick={() => { videoRef.current?.pause(); setModelView(m => !m); }}>{t("Model's frame")}</Toggle>
          <Toggle on={!fit} onClick={() => setFit(f => !f)}>{t("100% size")}</Toggle>
        </div>

        <Timeline det={det} thr={thr} frame={frame} polyps={polyps} candidates={toReview} onSeek={pauseAt} />
        <ZoomStrip det={det} thr={thr} frame={frame} polyp={selPolyp} onSeek={pauseAt} />

        <p className="text-xs text-gray-500 leading-relaxed">
          <Swatch c={COLORS.above} /> {t("model box ≥ threshold")} · <Swatch c={COLORS.below} dashed /> {t("below threshold (hidden live)")} ·{" "}
          <Swatch c={COLORS.track} /> {t("tracked back")} · <Swatch c={COLORS.first} /> {t("first visible")} ·{" "}
          {t("Keys: Space play, ←/→ one frame, Shift = 15 frames, D draw, V valid, X false alarm, B track back, F set first visible.")}
        </p>
      </div>

      {/* ----- side panel ----- */}
      <aside className="xl:w-96 shrink-0 space-y-3">
        <div className="rounded-lg border border-gray-800 p-3 space-y-2">
          <div className="flex items-center justify-between text-sm">
            <span>{t("Threshold")}</span>
            <span className="font-mono">{thr.toFixed(2)}</span>
          </div>
          <input type="range" min={det.score_floor ?? 0.05} max={0.9} step={0.01} value={thr}
                 onChange={e => setThr(Number(e.target.value))} className="w-full" />
          <p className="text-xs text-gray-500">
            {t("Live app uses {l}. Lower it to list weaker detections too.", { l: det.live_threshold ?? 0.3 })}
            {" "}
            {saveState === "saving" ? t("Saving…") : saveState === "saved" ? t("Saved.") : saveState === "error" ? <span className="text-red-400">{t("Not saved!")}</span> : null}
          </p>
        </div>

        {msg && <div className="rounded-lg bg-sky-950 border border-sky-800 text-sky-100 text-sm p-3">{msg}</div>}

        {selCand && <CandidatePanel c={selCand} tAt={tAt} onGo={() => pauseAt(selCand.peak)}
                                    onStart={() => pauseAt(selCand.start)} onDecide={s => decide(selCand, s)} />}
        {selPolyp && (
          <PolypPanel p={selPolyp} det={det} thr={thr} frame={frame} tAt={tAt} tracking={tracking}
                      onSeek={pauseAt} onTrack={trackBack} onFirst={setFirstVisible}
                      onRemoved={() => updatePolyp(selPolyp.id, { removed_frame: frame })}
                      onStatus={s => updatePolyp(selPolyp.id, { status: s })}
                      onNote={note => updatePolyp(selPolyp.id, { note })}
                      onDelete={() => { updatePolyps(ps => ps.filter(p => p.id !== selPolyp.id)); setSel(null); }} />
        )}

        <div className="rounded-lg border border-gray-800">
          <div className="flex text-sm border-b border-gray-800">
            {([["review", t("To review"), toReview.length], ["valid", t("Valid polyps"), valid.length],
               ["fp", t("False alarms"), fps.length]] as const).map(([k, label, c]) => (
              <button key={k} onClick={() => setTab(k)}
                      className={`flex-1 px-2 py-2 ${tab === k ? "bg-gray-800 text-white" : "text-gray-400 hover:text-white"}`}>
                {label} <span className="text-gray-500">({c})</span>
              </button>
            ))}
          </div>
          <div className="max-h-[50vh] overflow-auto divide-y divide-gray-900">
            {tab === "review" && toReview.map(c => (
              <Row key={c.key} active={selCand?.key === c.key}
                   onClick={() => { setSel({ kind: "cand", key: c.key }); setMsg(null); pauseAt(c.peak); }}>
                <span className="font-mono w-12" style={{ color: COLORS.above }}>{c.score.toFixed(2)}</span>
                <span className="font-mono text-gray-300">{fmtTime(tAt(c.peak))}</span>
                <span className="text-gray-500 text-xs">{c.frames} {t("frames")}</span>
              </Row>
            ))}
            {tab === "review" && !toReview.length && <Empty>{t("Nothing left to review at this threshold.")}</Empty>}
            {tab === "valid" && valid.map(p => {
              const fire = modelFirstFire(p, det.boxes, thr);
              return (
                <Row key={p.id} active={selPolyp?.id === p.id}
                     onClick={() => { setSel({ kind: "polyp", id: p.id }); setMsg(null);
                                      pauseAt(p.first_visible?.frame ?? p.candidate?.peak ?? p.anchor_frame ?? 0); }}>
                  <span className="font-mono text-gray-300">{fmtTime(tAt(p.first_visible?.frame ?? p.candidate?.peak ?? p.anchor_frame ?? 0))}</span>
                  <span className="text-xs text-gray-400">{p.source === "manual" ? t("model missed") : p.candidate?.score.toFixed(2)}</span>
                  <span className="text-xs ml-auto">
                    {!p.first_visible ? <span className="text-amber-400">{t("first frame not set")}</span>
                      : fire == null ? <span className="text-red-400">{t("model never fired")}</span>
                      : <span className="text-gray-300">{t("model +{s} s", { s: ((tAt(fire) - tAt(p.first_visible.frame)) / 1000).toFixed(1) })}</span>}
                  </span>
                </Row>
              );
            })}
            {tab === "valid" && (
              <button onClick={addManual} className="w-full text-left px-3 py-2 text-sm text-emerald-300 hover:bg-gray-900">
                + {t("Add a polyp the model missed (at this frame)")}
              </button>
            )}
            {tab === "fp" && fps.map(p => (
              <Row key={p.id} active={selPolyp?.id === p.id}
                   onClick={() => { setSel({ kind: "polyp", id: p.id }); setMsg(null); pauseAt(p.candidate?.peak ?? p.anchor_frame ?? 0); }}>
                <span className="font-mono w-12 text-red-300">{p.candidate?.score.toFixed(2) ?? "—"}</span>
                <span className="font-mono text-gray-300">{fmtTime(tAt(p.candidate?.peak ?? p.anchor_frame ?? 0))}</span>
              </Row>
            ))}
            {tab === "fp" && !fps.length && <Empty>{t("No false alarms marked yet.")}</Empty>}
          </div>
        </div>
      </aside>
    </div>
  );
}

// ---- side-panel pieces ----------------------------------------------------

function CandidatePanel({ c, tAt, onGo, onStart, onDecide }: {
  c: Candidate; tAt: (i: number) => number; onGo: () => void; onStart: () => void;
  onDecide: (s: Polyp["status"]) => void;
}) {
  const { t } = useLanguage();
  return (
    <div className="rounded-lg border border-yellow-700/60 p-3 space-y-2 text-sm">
      <div className="font-medium">{t("Model candidate")} · {t("score")} {c.score.toFixed(2)}</div>
      <div className="text-gray-400 text-xs">
        {t("Seen from {a} to {b} ({k} frames above threshold).", { a: fmtTime(tAt(c.start)), b: fmtTime(tAt(c.end)), k: c.frames })}
      </div>
      <div className="flex gap-2 text-xs">
        <Btn onClick={onGo}>{t("Go to best frame")}</Btn>
        <Btn onClick={onStart}>{t("Go to its first frame")}</Btn>
      </div>
      <p className="text-xs text-gray-400">{t("Press play and watch forward: is it removed? Then decide.")}</p>
      <div className="flex gap-2">
        <button onClick={() => onDecide("valid")} className="flex-1 py-2 rounded bg-emerald-700 hover:bg-emerald-600">
          {t("Valid polyp")} (V)
        </button>
        <button onClick={() => onDecide("fp")} className="flex-1 py-2 rounded bg-red-800 hover:bg-red-700">
          {t("Not a polyp")} (X)
        </button>
      </div>
    </div>
  );
}

function PolypPanel({ p, det, thr, frame, tAt, tracking, onSeek, onTrack, onFirst, onRemoved, onStatus, onNote, onDelete }: {
  p: Polyp; det: Detections; thr: number; frame: number; tAt: (i: number) => number; tracking: boolean;
  onSeek: (i: number) => void; onTrack: () => void; onFirst: () => void; onRemoved: () => void;
  onStatus: (s: Polyp["status"]) => void; onNote: (n: string) => void; onDelete: () => void;
}) {
  const { t } = useLanguage();
  const span = polypSpan(p);
  const trackFirst = p.track?.points.length ? p.track.points[0].i : null;
  const fire = modelFirstFire(p, det.boxes, thr);
  if (p.status === "fp") {
    return (
      <div className="rounded-lg border border-red-800/70 p-3 space-y-2 text-sm">
        <div className="font-medium text-red-300">{t("False alarm")} · {t("score")} {p.candidate?.score.toFixed(2) ?? "—"}</div>
        <div className="flex gap-2 text-xs">
          {p.candidate && <Btn onClick={() => onSeek(p.candidate!.peak)}>{t("Go to best frame")}</Btn>}
          <Btn onClick={() => onStatus("valid")}>{t("Actually a polyp")}</Btn>
          <Btn onClick={onDelete}>{t("Undo (back to review)")}</Btn>
        </div>
      </div>
    );
  }
  return (
    <div className="rounded-lg border border-emerald-700/70 p-3 space-y-3 text-sm">
      <div className="font-medium text-emerald-300">
        {t("Valid polyp")}{p.source === "manual" ? ` · ${t("model missed")}` : p.candidate ? ` · ${t("score")} ${p.candidate.score.toFixed(2)}` : ""}
      </div>

      <div className="space-y-1">
        <button onClick={onTrack} disabled={tracking}
                className="w-full py-2 rounded bg-cyan-800 hover:bg-cyan-700 disabled:opacity-50">
          {tracking ? t("Tracking back…") : t("Track back from this frame (B)")}
        </button>
        {trackFirst != null && (
          <div className="flex items-center gap-2 text-xs text-gray-300">
            <span>{t("Tracker reached frame {f}", { f: trackFirst })} ({fmtTime(tAt(trackFirst))})</span>
            <Btn onClick={() => onSeek(trackFirst)}>{t("Go")}</Btn>
          </div>
        )}
      </div>

      <div className="space-y-1">
        <button onClick={onFirst} className="w-full py-2 rounded bg-emerald-700 hover:bg-emerald-600">
          {t("Set first visible = frame {f} (F)", { f: frame })}
        </button>
        {p.first_visible ? (
          <div className="flex items-center gap-2 text-xs text-gray-300">
            <span>{t("First visible: frame {f}", { f: p.first_visible.frame })} ({fmtTime(tAt(p.first_visible.frame))}){!p.first_visible.box && ` · ${t("no box")}`}</span>
            <Btn onClick={() => onSeek(p.first_visible!.frame)}>{t("Go")}</Btn>
          </div>
        ) : <div className="text-xs text-amber-400">{t("First visible frame not set yet.")}</div>}
      </div>

      {p.first_visible && (
        <div className="rounded bg-gray-900 p-2 text-xs">
          {fire == null
            ? <span className="text-red-300">{t("At threshold {thr} the model never fired on this polyp.", { thr: thr.toFixed(2) })}</span>
            : <span>{t("At threshold {thr} the model first fired at frame {f}: {s} s after it became visible.",
                       { thr: thr.toFixed(2), f: fire, s: ((tAt(fire) - tAt(p.first_visible.frame)) / 1000).toFixed(1) })}{" "}
                <button className="underline text-gray-300" onClick={() => onSeek(fire)}>{t("Go")}</button></span>}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2 text-xs">
        <Btn onClick={onRemoved}>{t("Mark removed at this frame")}</Btn>
        {p.removed_frame != null && (
          <span className="text-gray-300">{t("Removed: {t}", { t: fmtTime(tAt(p.removed_frame)) })}{" "}
            <button className="underline" onClick={() => onSeek(p.removed_frame!)}>{t("Go")}</button></span>
        )}
      </div>

      <input defaultValue={p.note ?? ""} key={p.id} onBlur={e => onNote(e.target.value)}
             placeholder={t("Note (optional)")}
             className="w-full bg-gray-900 border border-gray-700 rounded px-2 py-1 text-xs" />

      <div className="flex gap-2 text-xs text-gray-400">
        {span && <span>{t("frames {a}–{b}", { a: span[0], b: span[1] })}</span>}
        <span className="flex-1" />
        <button className="underline" onClick={() => onStatus("fp")}>{t("Not a polyp after all")}</button>
        <button className="underline" onClick={onDelete}>{t("Delete")}</button>
      </div>
    </div>
  );
}

// ---- timelines ------------------------------------------------------------

/** Whole video: top score per pixel column (max over the frames it covers, so
 *  a short spike never vanishes), the threshold, decided polyps and the playhead. */
function Timeline({ det, thr, frame, polyps, candidates, onSeek }: {
  det: Detections; thr: number; frame: number; polyps: Polyp[]; candidates: Candidate[]; onSeek: (i: number) => void;
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  const n = det.t_ms.length;
  const tops = useMemo(() => det.boxes.map(bs => bs.reduce((m, b) => Math.max(m, b[4]), 0)), [det]);
  useEffect(() => {
    const c = ref.current;
    if (!c || !n) return;
    const dpr = window.devicePixelRatio || 1;
    const W = (c.width = c.clientWidth * dpr), H = (c.height = c.clientHeight * dpr);
    const g = c.getContext("2d")!;
    g.clearRect(0, 0, W, H);
    const plotH = H - 10 * dpr;
    for (let x = 0; x < W; x++) {
      const a = Math.floor((x / W) * n), b = Math.max(a + 1, Math.floor(((x + 1) / W) * n));
      let m = 0;
      for (let i = a; i < b && i < n; i++) m = Math.max(m, tops[i]);
      g.fillStyle = m >= thr ? COLORS.above : "#475569";
      g.fillRect(x, plotH - m * plotH, 1, m * plotH);
    }
    g.strokeStyle = "#f59e0b"; g.setLineDash([6 * dpr, 4 * dpr]); g.lineWidth = dpr;
    g.beginPath(); g.moveTo(0, plotH - thr * plotH); g.lineTo(W, plotH - thr * plotH); g.stroke();
    g.setLineDash([]);
    const X = (i: number) => (i / n) * W;
    for (const c2 of candidates) { g.fillStyle = "#facc15"; g.fillRect(X(c2.peak) - dpr, H - 9 * dpr, 2 * dpr, 4 * dpr); }
    for (const p of polyps) {
      const s = polypSpan(p);
      if (!s) continue;
      g.fillStyle = p.status === "valid" ? COLORS.first : "#ef4444";
      g.fillRect(X(s[0]), H - 5 * dpr, Math.max(2 * dpr, X(s[1]) - X(s[0])), 5 * dpr);
    }
    g.fillStyle = "#fff";
    g.fillRect(X(frame) - dpr, 0, 2 * dpr, H);
  }, [det, tops, thr, frame, polyps, candidates, n]);
  const click = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    onSeek(Math.round(((e.clientX - r.left) / r.width) * (n - 1)));
  };
  return <canvas ref={ref} onClick={click} className="w-full h-16 bg-gray-950 rounded cursor-pointer" />;
}

/** ±10 s around the playhead, one bar per frame: shows the weak scores before
 *  the first confident detection, the tracked span and the first-visible frame. */
function ZoomStrip({ det, thr, frame, polyp, onSeek }: {
  det: Detections; thr: number; frame: number; polyp: Polyp | null; onSeek: (i: number) => void;
}) {
  const { t } = useLanguage();
  const ref = useRef<HTMLCanvasElement>(null);
  const HALF = 150;  // frames each side, about 10 s at 15 fps
  const n = det.t_ms.length;
  useEffect(() => {
    const c = ref.current;
    if (!c) return;
    const dpr = window.devicePixelRatio || 1;
    const W = (c.width = c.clientWidth * dpr), H = (c.height = c.clientHeight * dpr);
    const g = c.getContext("2d")!;
    g.clearRect(0, 0, W, H);
    const a = frame - HALF, bw = W / (2 * HALF + 1);
    const plotH = H - 8 * dpr;
    const tracked = new Set(polyp?.track?.points.map(q => q.i) ?? []);
    for (let k = 0; k <= 2 * HALF; k++) {
      const i = a + k;
      if (i < 0 || i >= n) continue;
      const m = det.boxes[i].reduce((s, b) => Math.max(s, b[4]), 0);
      g.fillStyle = m >= thr ? COLORS.above : "#64748b";
      g.fillRect(k * bw, plotH - m * plotH, Math.max(1, bw - 0.5), m * plotH);
      if (tracked.has(i)) { g.fillStyle = COLORS.track; g.fillRect(k * bw, H - 6 * dpr, Math.ceil(bw), 4 * dpr); }
    }
    g.strokeStyle = "#f59e0b"; g.setLineDash([6 * dpr, 4 * dpr]); g.lineWidth = dpr;
    g.beginPath(); g.moveTo(0, plotH - thr * plotH); g.lineTo(W, plotH - thr * plotH); g.stroke();
    g.setLineDash([]);
    const mark = (i: number | null | undefined, color: string) => {
      if (i == null || i < a || i > a + 2 * HALF) return;
      g.fillStyle = color; g.fillRect((i - a) * bw, 0, 2 * dpr, H);
    };
    mark(polyp?.first_visible?.frame, COLORS.first);
    mark(polyp?.removed_frame, "#a78bfa");
    g.fillStyle = "#fff";
    g.fillRect(HALF * bw + bw / 2 - dpr, 0, 2 * dpr, H);
  }, [det, thr, frame, polyp, n]);
  const click = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    onSeek(frame - HALF + Math.floor(((e.clientX - r.left) / r.width) * (2 * HALF + 1)));
  };
  return (
    <div>
      <canvas ref={ref} onClick={click} className="w-full h-14 bg-gray-950 rounded cursor-pointer" />
      <p className="text-[11px] text-gray-500 mt-0.5">{t("Zoom: ±10 s around the current frame, one bar per frame.")}</p>
    </div>
  );
}

// ---- small UI bits ----------------------------------------------------------

function Btn({ children, onClick, title, strong }: { children: React.ReactNode; onClick: () => void; title?: string; strong?: boolean }) {
  return (
    <button onClick={onClick} title={title}
            className={`px-2.5 py-1 rounded border ${strong ? "border-gray-400 bg-gray-800" : "border-gray-700"} hover:border-gray-400`}>
      {children}
    </button>
  );
}
function Toggle({ on, onClick, children, title }: { on: boolean; onClick: () => void; children: React.ReactNode; title?: string }) {
  return (
    <button onClick={onClick} title={title}
            className={`px-2.5 py-1 rounded border text-xs ${on ? "border-sky-500 bg-sky-900 text-white" : "border-gray-700 text-gray-400"}`}>
      {children}
    </button>
  );
}
function Row({ children, onClick, active }: { children: React.ReactNode; onClick: () => void; active: boolean }) {
  return (
    <button onClick={onClick}
            className={`w-full flex items-center gap-3 px-3 py-2 text-sm text-left ${active ? "bg-gray-800" : "hover:bg-gray-900"}`}>
      {children}
    </button>
  );
}
function Empty({ children }: { children: React.ReactNode }) {
  return <p className="px-3 py-4 text-sm text-gray-500">{children}</p>;
}
function Swatch({ c, dashed }: { c: string; dashed?: boolean }) {
  return <span className="inline-block w-3 h-2 align-middle mx-0.5" style={{ border: `2px ${dashed ? "dashed" : "solid"} ${c}` }} />;
}
