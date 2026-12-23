# Plan: label our videos to measure (and fix) late polyp detection

Status: **steps 0–2 done** (2026-12-23); step 3 (labeling) is next. Written 2026-12-23. Open questions at the bottom.

## Problem

In clinic use, the model seems to detect a polyp only *after* the doctor has already
seen it and moved toward it. A detector that fires after the doctor is of little use.

## Goal

Measure the **detection delay** for each polyp:

    delay = (first frame the model fires) − (first frame the polyp is visible)

Then use that number to compare fixes: settings changes, other models, fine-tuning
(retraining the model a little on our own videos).

## Key decisions (and why)

1. **Find polyps from the doctor's actions, not from the model.**
   If we only label polyps the model found, we never see the ones it missed completely,
   and those are the worst cases. Anchors: removal tool (snare/forceps) appears, the scope
   stops and zooms in. Model output is shown only as a hint.
   Example: the model fires at 4:10, but the snare appears at 7:30 on a different polyp
   the model never flagged. Labeling only model hits would miss that polyp.

2. **Check whether today's model already sees the polyp earlier, but stays hidden.**
   Cheap explanations to rule out before trying new models:
   - **Confidence threshold:** the model may score the polyp 0.2 early, while the app
     shows only scores above its threshold.
   - **Confirmation logic:** `frame_gate` / tracker may need several frames in a row
     before a box is shown.
   - **Resolution:** frames are shrunk to 320px, then the model scales them back up to 640
     (known issue, see the project CLAUDE.md).
   So the offline run saves **all** detections down to score ~0.05 for every frame.
   Any threshold can then be tested later without re-running.

3. **Also label stretches with no polyp.** Delay alone is misleading: a model that draws
   boxes everywhere would look perfect. Report delay together with false alarms (boxes on
   non-polyps, e.g. per minute).

4. **Labeling tool: a small custom page in our app** (pending confirmation, see Q2).
   It reuses the app's login and recording access. CVAT (a ready-made open-source
   labeling tool) is heavy to install on a nearly full server and doesn't support the
   "jump back to first appearance" workflow well.

## Technical risks

- **Frame numbers must match.** Browser-recorded `.webm` files often have uneven frame
  timing, and browsers seek in them inaccurately. If the labeling page's "frame 5120" is a
  different picture than the model's frame 5120, every delay is wrong.
  → The server decodes each video once into numbered frames. Both the model run and the
  labeling page use those numbers.
- **The server GPU (RTX A2000 12 GB) is shared with the live clinic app.** A batch run
  during clinic hours (~06:45–20:50 Tehran) could slow live detection for the doctor.
  → Run batches at night or at low priority. Videos are queued, not run in parallel:
  parallel runs on one GPU barely help. Show one progress bar per video.
- **Privacy:** videos stay on `noormind-iran`, per `documents/recorded-videos.md`.
  Nothing is downloaded and nothing goes to outside services (including Modal).
  The batch run uses the server's own GPU.

## Steps

| # | Step | Output | Rough time |
|---|---|---|---|
| 0 | Pick videos: in range, longer than 5 min, newest first, take 5 | A list | ~10 min |
| 1 | Offline run on the server: decode frames, save all detections down to score ~0.05, progress page | One results file per video | ~½ day to build, ~30 min to run |
| 2 | Labeling page (done: `/labeling/label`, see below) | Labeling tool | ~1 day |
| 3 | Label the 5 videos (user) | About 10–20 polyps | ~1–2 h |
| 4 | Report: delay per polyp at the current settings vs. lower thresholds, plus false alarms | First real answer | ~1 h |
| 5 | Decide: settings fix, then try other models on the same test set (our YOLO11m first, it's free), then fine-tune once ~50+ polyps are labeled | Next plan | — |

### The labeling page (step 2, built 2026-12-23)

`/labeling` → "Label this video" on a finished recording. Code:
`frontend/src/components/LabelingWorkspace.tsx`, logic in `frontend/src/lib/labeling.ts`,
API in `backend/routes/labeling.py`.

- Plays the **original full-size recording**, streamed (the existing recordings video
  endpoint). Frame numbers come from the model run's own per-frame timestamps, so frame N on
  the page is frame N in the model's output. "Model's frame" shows the saved JPEG over the
  video to check they match.
- **Candidate list:** the model's boxes at or above a threshold you set with a slider, linked
  across nearby frames into one entry per polyp, sorted by score. Click one: the video jumps
  to its best frame.
- Play forward, decide by eye: **Valid polyp** or **Not a polyp** (goes to the false-alarm list).
- For a valid polyp, find where it first appears, two ways that work together:
  **Track back** (`backend/services/backtrack.py`: optical flow from `video-label`, copied as
  `propagate.py`, with template matching as fallback for fast scope motion; follows the box back
  until it loses it, up to 900 frames per run, and draws the tracked box on every frame, also
  while playing), and stepping frame by frame with ←/→.
  Measured on 9 real candidates: 6 followed back 28–60 s at 8–17 ms/frame; 3 stopped at once,
  where the whole picture changed between frames (glare, fast motion). A long run can mean
  the tracker followed tissue, not the polyp: always check it by eye.
  Then **Set first visible** on the right frame.
- Every frame shows all model boxes with scores, including the low ones the live app hid
  (dashed). The zoom strip shows ±10 s of per-frame scores around the playhead.
- Polyps the model missed: "Add a polyp the model missed", draw a box, track back.
- Saved after every change to `labels.json` next to the batch output (NFS, stays on the server).

### What gets labeled for each polyp

- `first_visible` frame + a box on it (the key label)
- `removed` frame (proves it is a real polyp), if the doctor removed it
- Optional: a few boxes after `first_visible`. Cheap to add, useful for fine-tuning later.

Computed from the saved model output, not labeled by hand: the first frame the model
fires, at each threshold.

## Video selection (step 0, done 2026-12-23)

"In range" (confirmed by the user) = account `masoud.clinic`, Sunday–Wednesday,
recording **starts** 13:00–15:59 Tehran time, from 2026-12-02. Accessed with the filter
script in `documents/recorded-videos.md`, plus a minimum length of 5 min.

Result: **29 of 57** in-range videos are ≥ 5 min. The first batch is the 5 newest:

| Tehran start | Length | Size | Path (under `backend/data/`) |
|---|---|---|---|
| 2026-12-22 Tue 14:23 | 15.1 min | 435 MB | `recordings/f1b4c6d4/09eb78443894.mp4` |
| 2026-12-22 Tue 14:13 | 5.1 min | 152 MB | `recordings/30b05d31/5952b9c7db97.mp4` |
| 2026-12-22 Tue 13:03 | 9.7 min | 266 MB | `recordings/be836830/181d2ce856d4.mp4` |
| 2026-12-21 Mon 15:38 | 12.7 min | 412 MB | `recordings/e65ca668/c9443b944707.mp4` |
| 2026-12-21 Mon 15:03 | 10.8 min | 300 MB | `recordings/d39b415b/82a26a4dee61.mp4` |

Notes for step 1:
- These are `.mp4` (newer recorder); videos from 2026-12-07 are `.webm` with no stored
  frame count.
- Frame rate is about **14–15 fps** (e.g. 13,176 frames in 15.1 min), not 25–30. One frame
  ≈ 70 ms, so "delay" can be measured fairly finely.
- Total ≈ 53 min of video, ≈ 47k frames.

## Open questions

1. ~~What does "in range" mean?~~ Resolved, see "Video selection".
2. **Custom labeling page or CVAT?** Default: custom page.
