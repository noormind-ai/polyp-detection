/**
 * Pure logic for the labeling workspace (components/LabelingWorkspace.tsx).
 * No React, no DOM, so `node --test frontend/tests/` can check it.
 *
 * Coordinates: every box is [x1, y1, x2, y2] (model boxes add a 5th value, the
 * score) in CROPPED full-resolution pixels: the picture area ("rect") cut out
 * of the original frame, as the model saw it. Add rect.x / rect.y to place a
 * box on the original video.
 */

export type XYXY = [number, number, number, number];
export type ModelBox = [number, number, number, number, number];

/** One "polyp found by the model" at a given threshold: boxes above the
 *  threshold linked across nearby frames. Built fresh whenever the threshold
 *  changes, so it is never stored; a decision about it becomes a Polyp. */
export interface Candidate {
  key: string;          // "start-peak", stable for one threshold
  start: number;        // first frame of the run
  end: number;          // last frame of the run
  peak: number;         // frame with the highest score
  score: number;        // that highest score
  box: XYXY;            // box at the peak frame
  frames: number;       // frames in the run that had a box above threshold
}

/** One tracker box. how: "flow" / "template" = found on that frame;
 *  "hold" = not found, last box carried over a blurry frame; "seed" = where you started it. */
export interface TrackPoint { i: number; box: XYXY; how?: "flow" | "template" | "hold" | "seed" }

/** One labeled object: owned by the labels file of ONE recording. */
export interface Polyp {
  id: string;
  source: "model" | "manual";         // found from a model candidate, or added by hand (model missed it)
  status: "valid" | "fp";             // fp = not a polyp (a false alarm)
  created_at: number;
  candidate?: Omit<Candidate, "key"> & { thr: number };  // the candidate it came from, if any
  anchor_frame?: number;              // manual ones: the frame it was added on
  first_visible?: { frame: number; box: XYXY | null } | null;
  removed_frame?: number | null;
  track?: { from: number; stopped: string; points: TrackPoint[] } | null;  // backward tracker output
  note?: string;
}

export interface Labels { polyps: Polyp[]; updated_at?: number; updated_by?: string }

export function iou(a: ArrayLike<number>, b: ArrayLike<number>): number {
  const ix = Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0]));
  const iy = Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));
  const inter = ix * iy;
  const ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter;
  return ua > 0 ? inter / ua : 0;
}

/**
 * Link boxes with score >= thr into runs across frames, then sort by peak
 * score (highest first). A box joins the open run whose last box overlaps it
 * (IoU >= minIou) and was seen at most maxGap frames ago; otherwise it starts
 * a new run. maxGap 10 is about 0.7 s at this footage's ~15 fps, so a polyp
 * that flickers below threshold for a few frames stays one candidate.
 */
export function groupCandidates(boxes: ModelBox[][], thr: number,
                                maxGap = 10, minIou = 0.1): Candidate[] {
  interface Run { start: number; end: number; peak: number; score: number; box: XYXY; last: XYXY; frames: number }
  const open: Run[] = [];
  const done: Run[] = [];
  for (let i = 0; i < boxes.length; i++) {
    for (let k = open.length - 1; k >= 0; k--) {
      if (i - open[k].end > maxGap) done.push(...open.splice(k, 1));
    }
    const used = new Set<Run>();
    const here = boxes[i].filter(b => b[4] >= thr).sort((a, b) => b[4] - a[4]);
    for (const b of here) {
      let best: Run | null = null, bestIou = minIou;
      for (const r of open) {
        if (used.has(r)) continue;
        const o = iou(r.last, b);
        if (o >= bestIou) { best = r; bestIou = o; }
      }
      const xyxy: XYXY = [b[0], b[1], b[2], b[3]];
      if (best) {
        used.add(best);
        if (best.end !== i) best.frames++;
        best.end = i;
        best.last = xyxy;
        if (b[4] > best.score) { best.score = b[4]; best.peak = i; best.box = xyxy; }
      } else {
        const r: Run = { start: i, end: i, peak: i, score: b[4], box: xyxy, last: xyxy, frames: 1 };
        open.push(r);
        used.add(r);
      }
    }
  }
  done.push(...open);
  return done
    .map(r => ({ key: `${r.start}-${r.peak}`, start: r.start, end: r.end, peak: r.peak,
                 score: r.score, box: r.box, frames: r.frames }))
    .sort((a, b) => b.score - a.score || a.start - b.start);
}

/** The frame on screen at media time `ms`: the last frame whose timestamp is
 *  <= ms (half a millisecond of slack for float rounding). Binary search. */
export function frameAt(t_ms: number[], ms: number): number {
  let lo = 0, hi = t_ms.length - 1;
  if (hi < 0) return 0;
  if (ms < t_ms[0]) return 0;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (t_ms[mid] <= ms + 0.5) lo = mid; else hi = mid - 1;
  }
  return lo;
}

/** Where to seek (in seconds) to show frame i: halfway to the next frame, so
 *  rounding in the browser's seek can't land on a neighbour. The file has a
 *  variable frame rate, so this uses each frame's own timestamp. */
export function seekTime(t_ms: number[], i: number): number {
  if (!t_ms.length) return 0;
  i = Math.max(0, Math.min(t_ms.length - 1, i));
  const next = i + 1 < t_ms.length ? t_ms[i + 1] : t_ms[i] + 40;
  return (t_ms[i] + next) / 2 / 1000;
}

/** Frame span a polyp covers, for hiding candidates that are already decided. */
export function polypSpan(p: Polyp): [number, number] | null {
  const f: number[] = [];
  if (p.candidate) f.push(p.candidate.start, p.candidate.end);
  if (p.anchor_frame != null) f.push(p.anchor_frame);
  if (p.first_visible) f.push(p.first_visible.frame);
  if (p.track) for (const t of p.track.points) f.push(t.i);
  if (p.track) f.push(p.track.from);
  return f.length ? [Math.min(...f), Math.max(...f)] : null;
}

/** The polyp's box at frame i, if one is known there (first-visible box,
 *  tracker box, or the candidate's peak box). */
export function polypBoxAt(p: Polyp, i: number): XYXY | null {
  if (p.first_visible?.frame === i && p.first_visible.box) return p.first_visible.box;
  const t = p.track?.points.find(q => q.i === i);
  if (t) return t.box;
  if (p.candidate?.peak === i) return p.candidate.box;
  return null;
}

/** The decided polyp a candidate belongs to, if any: its peak lies inside the
 *  polyp's span and, where the polyp has a box on that frame, they overlap. */
export function coveringPolyp(c: Candidate, polyps: Polyp[]): Polyp | null {
  for (const p of polyps) {
    const s = polypSpan(p);
    if (!s) continue;
    const overlapsInTime = c.start <= s[1] && c.end >= s[0];
    if (!overlapsInTime) continue;
    const b = polypBoxAt(p, c.peak);
    if (b && iou(b, c.box) <= 0) continue;
    if (!b && (c.peak < s[0] || c.peak > s[1])) continue;
    return p;
  }
  return null;
}

/** Merge a new backward-tracker run into the old one: the new run replaces
 *  every old point at or before its start frame, later old points stay. */
export function mergeTrack(old: TrackPoint[] | undefined, from: number, fresh: TrackPoint[]): TrackPoint[] {
  const keep = (old || []).filter(t => t.i > from);
  return [...fresh, ...keep].sort((a, b) => a.i - b.i);
}

/**
 * When did the model first fire on this polyp, at threshold thr? Searches
 * from its first-visible frame forward to the end of its span, for a box >= thr
 * that overlaps the polyp's known box on that frame (or any box >= thr where no
 * polyp box is known). Returns the frame, or null if it never fired.
 */
export function modelFirstFire(p: Polyp, boxes: ModelBox[][], thr: number): number | null {
  const s = polypSpan(p);
  if (!s || !p.first_visible) return null;
  const end = Math.max(s[1], p.removed_frame ?? 0);
  for (let i = p.first_visible.frame; i <= end && i < boxes.length; i++) {
    const own = polypBoxAt(p, i);
    for (const b of boxes[i]) {
      if (b[4] < thr) continue;
      if (!own || iou(own, b) > 0) return i;
    }
  }
  return null;
}

export const fmtTime = (ms: number) => {
  const s = Math.max(0, ms) / 1000;
  return `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, "0")}`;
};
