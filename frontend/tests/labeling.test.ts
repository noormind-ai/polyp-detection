// Run: node --test frontend/tests/   (Node >= 22.18 runs .ts directly)
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  groupCandidates, frameAt, seekTime, coveringPolyp, mergeTrack, modelFirstFire,
  type ModelBox, type Polyp,
} from "../src/lib/labeling.ts";

const B = (x: number, s: number): ModelBox => [x, 10, x + 40, 50, s];

test("boxes on nearby frames that overlap become one candidate", () => {
  const boxes: ModelBox[][] = [[], [B(0, 0.4)], [B(2, 0.7)], [], [B(4, 0.5)], []];
  const [c, ...rest] = groupCandidates(boxes, 0.3);
  assert.equal(rest.length, 0);
  assert.deepEqual([c.start, c.end, c.peak, c.score, c.frames], [1, 4, 2, 0.7, 3]);
});

test("the threshold decides what counts, and candidates sort by score", () => {
  const boxes: ModelBox[][] = [[B(0, 0.2)], [B(0, 0.25)], [], [B(300, 0.9)]];
  assert.equal(groupCandidates(boxes, 0.3).length, 1);
  const low = groupCandidates(boxes, 0.15);
  assert.deepEqual(low.map(c => c.score), [0.9, 0.25]);
});

test("a long gap or a far-away box starts a new candidate", () => {
  const boxes: ModelBox[][] = Array.from({ length: 30 }, () => []);
  boxes[0] = [B(0, 0.5)];
  boxes[20] = [B(0, 0.5)];              // 20 frames later: past maxGap 10
  boxes[21] = [B(0, 0.5), B(500, 0.6)]; // same frame, other place
  assert.equal(groupCandidates(boxes, 0.3).length, 3);
});

test("frameAt finds the frame on screen, seekTime lands inside it", () => {
  const t = [0, 15, 52, 92, 136];
  assert.equal(frameAt(t, 0), 0);
  assert.equal(frameAt(t, 51), 1);
  assert.equal(frameAt(t, 52), 2);
  assert.equal(frameAt(t, 9999), 4);
  for (let i = 0; i < t.length; i++) assert.equal(frameAt(t, seekTime(t, i) * 1000), i);
});

test("a decided polyp hides its candidate, not others", () => {
  const boxes: ModelBox[][] = [[B(0, 0.5)], [B(0, 0.6)], [], [], [], [], [], [], [], [], [], [], [], [B(400, 0.8)]];
  const cands = groupCandidates(boxes, 0.3);
  const first = cands.find(c => c.start === 0)!;
  const p: Polyp = { id: "p", source: "model", status: "fp", created_at: 0,
                     candidate: { ...first, thr: 0.3 } };
  assert.equal(coveringPolyp(first, [p]), p);
  assert.equal(coveringPolyp(cands.find(c => c.start === 13)!, [p]), null);
});

test("a new tracker run replaces older points before its start", () => {
  const old = [5, 6, 7, 8].map(i => ({ i, box: [0, 0, 1, 1] as [number, number, number, number], how: "flow" as const }));
  const fresh = [5, 4, 3].map(i => ({ i, box: [9, 9, 9, 9] as [number, number, number, number], how: "flow" as const }));
  const m = mergeTrack(old, 6, fresh);
  assert.deepEqual(m.map(t => t.i), [3, 4, 5, 7, 8]);
  assert.equal(m[2].box[0], 9);
});

test("model delay: first box over threshold on the polyp, from first visible", () => {
  const boxes: ModelBox[][] = [[], [B(0, 0.1)], [B(0, 0.2)], [B(0, 0.35)], [B(0, 0.6)]];
  const p: Polyp = { id: "p", source: "model", status: "valid", created_at: 0,
                     candidate: { start: 3, end: 4, peak: 4, score: 0.6, box: [0, 10, 40, 50], frames: 2, thr: 0.3 },
                     first_visible: { frame: 1, box: [0, 10, 40, 50] } };
  assert.equal(modelFirstFire(p, boxes, 0.3), 3);
  assert.equal(modelFirstFire(p, boxes, 0.15), 2);
  assert.equal(modelFirstFire(p, boxes, 0.9), null);
});
