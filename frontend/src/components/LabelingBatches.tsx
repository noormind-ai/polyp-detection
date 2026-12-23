"use client";

/**
 * Labeling batches — step 1 of documents/polyp-labeling-plan.md.
 *
 * Shows each recording the offline model run (tools/label_batch.py) is working
 * on: its progress, the crop it chose with images to confirm it, and once done,
 * the model's top score over time. Reads /api/labeling (backend/routes/labeling.py).
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { useLanguage } from "@/lib/i18n";

const API = process.env.NEXT_PUBLIC_API_URL || "";
const POLL_MS = 5000;

interface Rect { x: number; y: number; w: number; h: number }
interface Progress {
  status: "queued" | "preparing" | "running" | "paused" | "done" | "error";
  frame?: number; total?: number; fps?: number; eta_s?: number | null; message?: string;
}
interface Rec {
  case_id: string; recording_id: string; path: string;
  started_at?: number; duration_ms?: number;
  progress: Progress;
  fov: { rect?: Rect; trimmed_fraction?: number; frame_w?: number; frame_h?: number };
  previews: string[];
}
interface Batch {
  batch: string; model: string; model_file?: string; imgsz?: number;
  live_threshold?: number; score_floor?: number; recordings: Rec[];
}

async function getJson<T>(path: string): Promise<T> {
  const r = await fetch(`${API}/api/labeling${path}`, { credentials: "include", cache: "no-store" });
  if (!r.ok) {
    const j = await r.json().catch(() => ({}));
    throw new Error(typeof j.detail === "string" ? j.detail : `Error ${r.status}`);
  }
  return r.json();
}

const tehran = (unix?: number) => unix
  ? new Date(unix * 1000).toLocaleString("en-GB", {
      timeZone: "Asia/Tehran", weekday: "short", day: "2-digit", month: "short",
      hour: "2-digit", minute: "2-digit",
    })
  : "—";
const mins = (s: number) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}`;

const STATUS_STYLE: Record<Progress["status"], string> = {
  queued: "bg-gray-800 text-gray-300",
  preparing: "bg-blue-900 text-blue-200",
  running: "bg-blue-700 text-white",
  paused: "bg-amber-800 text-amber-100",
  done: "bg-emerald-800 text-emerald-100",
  error: "bg-red-800 text-red-100",
};

/** Top model score per frame, as a strip. The dashed line is the live app's
 *  threshold: everything below it the doctor never saw on screen. */
function ScoreStrip({ batch, rec, threshold }: { batch: string; rec: string; threshold: number }) {
  const { t } = useLanguage();
  const ref = useRef<HTMLCanvasElement>(null);
  const [n, setN] = useState<number | null>(null);

  useEffect(() => {
    let off = false;
    getJson<{ t_ms: number[]; top: number[] }>(`/${batch}/${rec}/scores`).then(({ top }) => {
      if (off) return;
      setN(top.length);
      const c = ref.current;
      if (!c || !top.length) return;
      const W = (c.width = c.clientWidth * devicePixelRatio);
      const H = (c.height = 64 * devicePixelRatio);
      const g = c.getContext("2d")!;
      g.clearRect(0, 0, W, H);
      // One column per pixel: the max over the frames it covers, so a short
      // spike never disappears between samples.
      for (let x = 0; x < W; x++) {
        const a = Math.floor((x / W) * top.length), b = Math.max(a + 1, Math.floor(((x + 1) / W) * top.length));
        let m = 0;
        for (let i = a; i < b; i++) m = Math.max(m, top[i]);
        g.fillStyle = m >= threshold ? "#34d399" : "#64748b";
        g.fillRect(x, H - m * H, 1, m * H);
      }
      g.strokeStyle = "#f59e0b";
      g.setLineDash([6, 4]);
      g.beginPath();
      g.moveTo(0, H - threshold * H);
      g.lineTo(W, H - threshold * H);
      g.stroke();
    }).catch(() => setN(0));
    return () => { off = true; };
  }, [batch, rec, threshold]);

  return (
    <div>
      <canvas ref={ref} className="w-full h-16 bg-gray-950 rounded" />
      <p className="text-xs text-gray-500 mt-1">
        {n === null ? "…" : t("Top model score per frame ({n} frames). Green = above the live threshold {thr} (shown to the doctor); grey = below it (hidden).",
                              { n, thr: threshold })}
      </p>
    </div>
  );
}

function RecordingCard({ b, r }: { b: Batch; r: Rec }) {
  const { t } = useLanguage();
  const p = r.progress;
  const pct = p.total ? Math.min(100, (100 * (p.frame || 0)) / p.total) : p.status === "done" ? 100 : 0;
  const [showVideo, setShowVideo] = useState(false);
  const [big, setBig] = useState<string | null>(null);
  const img = (name: string) => `${API}/api/labeling/${b.batch}/${r.recording_id}/preview/${name}`;
  const samples = r.previews.filter(n => n.startsWith("sample_"));
  const inputs = r.previews.filter(n => n.startsWith("input_"));
  const rect = r.fov.rect;

  return (
    <section className="rounded-xl border border-gray-800 bg-gray-900/60 p-4 space-y-3">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <h2 className="font-semibold">{tehran(r.started_at)}</h2>
        <span className="text-sm text-gray-400">
          {r.duration_ms ? mins(r.duration_ms / 1000) : ""} · {t("case")} {r.case_id} · {r.recording_id}
        </span>
        <span className={`ms-auto text-xs px-2 py-0.5 rounded ${STATUS_STYLE[p.status]}`}>{t(p.status)}</span>
      </div>

      <div>
        <div className="h-2 rounded bg-gray-800 overflow-hidden">
          <div className={`h-full ${p.status === "error" ? "bg-red-500" : "bg-blue-500"} transition-all`}
               style={{ width: `${pct}%` }} />
        </div>
        <p className="text-xs text-gray-400 mt-1">
          {p.status === "error" ? p.message
            : p.status === "paused" ? t("Paused: a procedure is being recorded, so the GPU is left to live detection.")
            : p.status === "queued" ? t("Waiting for the videos before it.")
            : p.status === "preparing" ? t("Finding the picture area…")
            : t("Frame {f} of {n}", { f: p.frame || 0, n: p.total || "?" })
              + (p.status === "running" && p.eta_s != null ? ` · ${p.fps} fps · ${t("about {m} min left", { m: Math.ceil(p.eta_s / 60) })}` : "")}
        </p>
      </div>

      {rect && (
        <div className="space-y-2">
          <p className="text-sm">
            <span className="text-gray-400">{t("Crop")}: </span>
            {t("picture area x {x0}–{x1}, y {y0}–{y1} of {w}×{h}; {pct}% border removed.", {
              x0: rect.x, x1: rect.x + rect.w, y0: rect.y, y1: rect.y + rect.h,
              w: r.fov.frame_w ?? "?", h: r.fov.frame_h ?? "?",
              pct: Math.round((r.fov.trimmed_fraction ?? 0) * 100),
            })}
          </p>
          {samples.length > 0 && (
            <>
              <p className="text-xs text-gray-500">{t("Frames from across the video. The green box is what the model gets; check it holds all of the picture and none of the black.")}</p>
              <div className="grid grid-cols-3 sm:grid-cols-6 gap-1">
                {samples.map(n => (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img key={n} src={img(n)} alt={n} onClick={() => setBig(n)}
                       className="w-full rounded cursor-zoom-in border border-gray-800" />
                ))}
              </div>
            </>
          )}
          {inputs.length > 0 && (
            <>
              <p className="text-xs text-gray-500">{t("The first frames exactly as fed to the model ({s}×{s}, squeezed to a square like the live app).", { s: b.imgsz ?? 320 })}</p>
              <div className="grid grid-cols-6 sm:grid-cols-12 gap-1">
                {inputs.map(n => (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img key={n} src={img(n)} alt={n} onClick={() => setBig(n)}
                       className="w-full rounded cursor-zoom-in border border-gray-800" />
                ))}
              </div>
            </>
          )}
        </div>
      )}

      {p.status === "done" && (
        <ScoreStrip batch={b.batch} rec={r.recording_id} threshold={b.live_threshold ?? 0.3} />
      )}

      <div>
        {p.status === "done" && (
          <a href={`/labeling/label?b=${encodeURIComponent(b.batch)}&r=${encodeURIComponent(r.recording_id)}&c=${encodeURIComponent(r.case_id)}`}
             className="text-sm px-3 py-1.5 rounded-lg bg-emerald-700 hover:bg-emerald-600 me-2 inline-block">
            {t("Label this video")}
          </a>
        )}
        <button onClick={() => setShowVideo(v => !v)}
                className="text-sm px-3 py-1.5 rounded-lg border border-gray-700 hover:border-gray-500">
          {showVideo ? t("Hide video") : t("Play original video")}
        </button>
        {showVideo && (
          <video controls preload="metadata" className="mt-2 w-full rounded bg-black"
                 src={`${API}/api/recordings/${r.case_id}/${r.recording_id}/video`} />
        )}
      </div>

      {big && (
        <div className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4 cursor-zoom-out"
             onClick={() => setBig(null)}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={img(big)} alt={big} className="max-w-full max-h-full" style={{ imageRendering: big.startsWith("input_") ? "pixelated" : "auto" }} />
        </div>
      )}
    </section>
  );
}

export default function LabelingBatches() {
  const { t } = useLanguage();
  const [batches, setBatches] = useState<Batch[] | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setBatches(await getJson<Batch[]>("/batches"));
      setError("");
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);

  const active = batches?.some(b => b.recordings.some(r => !["done", "error"].includes(r.progress.status)));
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (!active) return;
    const id = setInterval(load, POLL_MS);
    return () => clearInterval(id);
  }, [active, load]);

  if (error) return <p className="text-red-400 py-6">{error}</p>;
  if (!batches) return <p className="text-gray-500 py-6">…</p>;
  if (!batches.length) return <p className="text-gray-500 py-6">{t("No labeling batches yet.")}</p>;

  return (
    <div className="space-y-8">
      {batches.map(b => {
        const done = b.recordings.filter(r => r.progress.status === "done").length;
        return (
          <div key={b.batch} className="space-y-3">
            <div>
              <h2 className="text-lg font-semibold">{b.batch}</h2>
              <p className="text-sm text-gray-400">
                {t("{d} of {n} videos done", { d: done, n: b.recordings.length })} · {b.model_file ?? b.model}
                {" · "}{t("scores kept down to {f} (live threshold {l})", { f: b.score_floor ?? "?", l: b.live_threshold ?? "?" })}
              </p>
            </div>
            {b.recordings.map(r => <RecordingCard key={r.recording_id} b={b} r={r} />)}
          </div>
        );
      })}
    </div>
  );
}
