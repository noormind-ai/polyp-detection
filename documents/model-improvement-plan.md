# Plan: detect polyps earlier, with fewer false alarms

Status: **draft, not started**. Written 2026-12-23. Builds on
[`polyp-labeling-plan.md`](polyp-labeling-plan.md) (the measurement step).

## Problem

In clinic use the model seems to fire only *after* the doctor has seen the polyp and
moved toward it. False alarms also feel high.

## Likely cause (to be confirmed by measurement)

**Training data, more than the model architecture.** Public polyp images are mostly
close-up, centred, well-lit polyps, which is what a polyp looks like *after* the doctor
approaches. A polyp at first appearance is small, at the edge of the frame, often
blurry. The model has seen few examples like that.

Two settings make it worse:

- **Resolution 320 px.** A polyp about 30 px wide in the full camera frame becomes
  about 8 px at 320. That is too small for the model to recognise.
- **One frame at a time, threshold 0.30.** The model may score the early polyp 0.15–0.25
  for many frames in a row, and every one of those frames is thrown away.

## Current state (checked 2026-12-23)

- Live model: **RT-DETR, TRUE-Colon weights, 320 px, threshold 0.30**
  (`backend/services/local_cpu.py:62`, server default `rtdetr`). Not YOLOv5m, as the
  project CLAUDE.md still says.
- A 640 px export exists on the server (`rtdetr640`, threshold 0.20) but has never been
  tested on live-quality video. YOLO11m (`tc-yolo11m-s123_320.onnx`) is also on the server.
- Tracking and the 2-of-3 persistence filter are **off** (ADR 0005).
- All past evaluations scored **single still frames** (1,164 and 7,166 doctor-labelled
  frames). Nothing has yet measured *when* the model first fires on a polyp.

### Already tried, don't repeat

| Tried | Result | Why it failed |
|---|---|---|
| Fine-tune YOLOv5m with hand-drawn boxes | No real gain, box quality dropped (mAP50-95 0.82 → 0.59) | Hand-drawn boxes were inconsistent in size |
| InfoColon frame-quality filter | Hid 58% of polyp frames | Didn't transfer to our footage |
| Box-crop false-positive classifier | Correctly kept only 60% of non-polyp boxes (n=25) | Too few negatives to learn from |
| 2-of-3 persistence filter | Turned off | Could only remove boxes, so only ever made detection later |

## How we measure success

Always on **held-out videos** (split by whole video, never by frame, or the score looks
too good):

1. **Time to first detection (TFD)** for each polyp = first frame the model fires minus
   the first frame the polyp is visible.
2. **% of polyps detected within 1 s** and **within 3 s** of first appearance.
3. **False alarms per minute** on stretches with no polyp.

Report all three together. A model that draws boxes everywhere has perfect TFD.

Reference point: commercial systems report about 0.6–1.5 s TFD. "Within 1 s" is a
realistic target. "Always before the doctor" may not be, since experienced doctors are
fast too.

## Steps

### Step 1 — measure, no training (about 1 week)

Uses the 5 videos already picked in `polyp-labeling-plan.md`.

| # | Task | Output |
|---|---|---|
| 1.1 | Offline run saves every detection down to score 0.05 for **three setups**: RT-DETR 320, RT-DETR 640, YOLO11m | One score file per video per setup |
| 1.2 | Label the 5 videos: first-visible frame + removal frame per polyp, plus no-polyp stretches | ~10–20 labelled polyps |
| 1.3 | Report TFD / % within 1 s and 3 s / false alarms per minute for each setup and threshold | First real answer |

**Key question this answers:** does the model already see the polyp early with a low
score (settings problem, cheap fix) or not at all (data problem, needs Step 2)?

### Step 2 — smarter decision rule, no training (2–3 days)

Replace the per-frame threshold with a **track-level decision**: follow each candidate
box across frames, then fire if

- **one frame is very confident** (e.g. ≥ 0.5), **or**
- **several frames in a row are mildly confident** (e.g. 4 frames ≥ 0.15).

Example: 0.15, 0.18, 0.20, 0.22 over 4 frames fires, even though each is below 0.30.
A single 0.35 flicker on a fold never builds a track, so it doesn't fire.

This can make detection **earlier and cut false alarms at the same time**. Tune the
numbers offline on the Step 1 score files: no re-running the model.

Published version of this idea: REPP (Sabater et al., IROS 2020). GPL-3.0, so use it for
offline comparison only. If it wins, write our own small version.

### Step 3 — fine-tune on our own videos (2–4 weeks, mostly labeling)

Low-cost labeling, in order of value:

1. **Backward labeling (REAL-Colon method).** Start at the frame the doctor removes the
   polyp, draw one box, let the `video-label` optical-flow tracker carry it back to first
   appearance, fix where it drifts. A few minutes per polyp, hundreds of boxed frames,
   including the early ones we lack. Tracked boxes are consistent, which avoids the
   YOLOv5m fine-tune failure.
2. **Free negatives.** In a fully reviewed video, every frame outside a polyp interval
   is "no polyp". Confident boxes there are **hard negatives** (things the model wrongly
   calls polyps, mostly folds). Most direct fix for false alarms.
3. **Pseudo-labels.** Run the best setup overnight on all ~29 in-range videos, keep
   confident detections, track them backwards in time. A human confirms a sample, using
   "did the doctor remove it" as the check. (Published examples: SATS, Consisaug.)

Training:

- Start from the **TRUE-Colon RT-DETR weights**, not from scratch.
- **Mix in the original public data** so the model doesn't forget what it knows.
- Low learning rate. Read `training/MODAL-PLAYBOOK.md` before any GPU run.
- Hold out ~10 videos for testing, never train on them.
- Compare against Step 2's best result with the same three metrics.

### Step 4 — later, only if Step 3 levels off

- **Active learning:** label only frames where models disagree or the score is unsure.
- **Endoscopy foundation models** (EndoDINO, GastroNet-5M): strong pre-trained features,
  but no ready-made box detector, and licences need checking.
- **Temporal detectors** (TSdetector and similar): need 50+ labelled polyps in video first.
- **Feedback capture as a label source:** clinic confirm/reject decisions become new
  labelled examples over time.

## Risks

- **Few polyps.** ~29 videos may hold only 30–60 polyps. Enough to measure, but
  fine-tuning gains may be modest, and a ~10-video test set gives wide error bars.
- **Shared GPU.** The server GPU (RTX A2000) also serves live clinic detection. Run
  batch jobs at night, or a doctor's live session may slow down.
- **Privacy.** Videos stay on `noormind-iran`. No download, no outside services
  (including Modal) for patient video. Fine-tuning on Modal is only possible with
  de-identified frames, and that needs a separate decision.
- **Licences.** REPP and Cosmo's evaluation tools are GPL-3.0: offline use only.
  Check foundation-model licences before any deployment.

## Open questions

1. Approve the order (measure → decision rule → fine-tune)? Default: yes.
2. Should the 640 px model be tested live in clinic after Step 1, if it wins offline?
   Default: yes, as an opt-in for one week.

## Sources

- [ENDOMIND-Advanced, time-to-first-detection metric](https://pmc.ncbi.nlm.nih.gov/articles/PMC9967208/)
- [Frame-by-frame analysis of a commercial CADe system](https://karger.com/dig/article/103/5/378/823189/Frame-by-Frame-Analysis-of-a-Commercially)
- [Uni Bamberg 2026 thesis, real-time detectors on clinical video](https://www.uni-bamberg.de/fileadmin/xai/studies/theses/2026/2026_Masterthesis_Schwab_Andreas.pdf)
- [REAL-Colon dataset and backward annotation protocol](https://pmc.ncbi.nlm.nih.gov/articles/PMC11127922/)
- [REPP post-processing](https://github.com/AlbertoSabater/Robust-and-efficient-post-processing-for-video-object-detection)
- [TSdetector](https://arxiv.org/abs/2409.19983)
- [Consecutive-frame features raise specificity](https://arxiv.org/pdf/2303.05871)
- [SATS teacher-student on unlabeled private video](https://pmc.ncbi.nlm.nih.gov/articles/PMC11356409)
- [Consisaug](https://arxiv.org/pdf/2404.11355)
- [Multi-center analysis of video polyp detection](https://arxiv.org/pdf/2603.04288)
- [EndoDINO](https://arxiv.org/pdf/2501.05488)
