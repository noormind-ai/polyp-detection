# Recorded videos — where they are and how to work with them

For any agent (AI coding agent) that needs to count, list, move, analyse or report on the clinic's
recorded procedure videos. Written 2026-12-23 by an agent that built a usage
report and moved the videos to network storage. Numbers below are dated; re-measure
before quoting them.

These are **patient procedure videos**. Treat them as private (see "Rules" at the end).

## Where they live

Everything is on **`noormind-iran`** (`ssh noormind-iran`, user `fati`), not on
call2fly.ai and not in this local clone.

```
/home/fati/noormind/polyp-detection/backend/data/
├── recordings/<case_id>/<recording_id>.json    metadata (small, always local)
├── recordings/<case_id>/<recording_id>.webm    the video (.mp4 / .mkv possible; see "ext" in the json)
├── recordings_archive/…                        same layout; older/test sessions (Aug–Oct 2026)
└── feedback/…                                  flagged frames + short clips, NOT the full recordings
```

- `case_id` is a random 8-hex id per procedure — never a patient name or MRN.
- One recording = one `.json` + one video file with the same `<recording_id>`.
- Feedback captures point *into* a recording via `recording_id` + `video_offset_ms`
  instead of storing their own copy of the footage.
- Code: `backend/routes/recordings.py` (browser upload + API),
  `backend/services/webrtc_recorder.py` (server-side recorder for WebRTC sessions).

## The video file may be a symlink to network storage

A nightly job moves finished videos to the NFS mount `/mnt/noormind`
(4 TB, a different machine) to keep the 156 GB local disk from filling up.

- Archived copy: `/mnt/noormind/polyp-recordings/<recordings|recordings_archive>/<case_id>/<id>.webm`
- The original path becomes a **symlink** to it, so the app, and your scripts,
  read the same path as before. `ls -l` shows `->`.
- Job: `tools/move_videos_to_archive.py`, run by `polyp-video-archive.timer`
  (units in `deploy/systemd/`), every day 20:00 UTC = **23:30 Tehran**.
  It moves anything not modified in the last hour, so same-day videos move too.
  Check it: `journalctl -u polyp-video-archive`.
- Dry run any time: `python3 tools/move_videos_to_archive.py` (add `--run` to move).
- The job refuses to run if `/mnt/noormind` is not a real mount (otherwise a dropped
  mount would make it copy onto the local disk).

Things that follow from this:

- **If the NFS machine is down, old videos won't play** (the symlink is broken: the API
  answers 404 "recording has no video data"). New recordings still write locally.
- **Deleting a recording in the app leaves the archived file behind.** The delete route
  calls `unlink` on the path, which removes the symlink only. Until that is fixed,
  deleting via the API frees no space and orphans the file on the NFS. If you delete by
  hand, remove the target too (`readlink -f` first).
- `du` on `recordings/` no longer shows the real size of the videos. Use `find -L`
  or `stat -L`, or look under `/mnt/noormind/polyp-recordings`.
- Do not `rsync`/`tar` the folders without deciding whether to follow symlinks (`-L`).

## Disk space

- Local disk is small. On 2026-12-17 it was **99% full (1.7 GB free)**. The recorder
  **refuses to start a recording below 2 GB free** (`MIN_FREE_DISK_MB`, shown to the
  user as "not enough free disk space"). After the move it had 45 GB free.
- Growth was about 4 GB per working day (≈ 26 MB per minute of video).
- Check: `ssh noormind-iran 'df -h /; du -xsb /home/fati/noormind/* | sort -rn | head'`.

## What is in the metadata json

Useful fields: `id`, `case_id`, `user` (account that recorded), `source`
(`camera` / `screen` / `replay`), `transport` (`webrtc`; absent = browser upload),
`mime`, `ext`, `width`, `height`, `started_at` / `ended_at` / `updated_at`
(Unix seconds, UTC), `duration_ms`, `frames`, `dropped_frames`, `status`,
`stop_reason` (`out-of-body`, `manual`, `tab-closed`, `disconnect`, …).

**`status` values** (owned by each recording, not the case):
`recording` → `closing` → `complete`. `interrupted` is **not stored**: the API computes
it at read time when a `recording`/`closing` one has not updated for 120 s. So raw
json files can say `recording` for a recording that died months ago. Many old ones do.

## Traps when analysing

1. **`duration_ms` is sometimes wrong.** On 2026-12-17, 17 WebRTC recordings (all from the
   clinic account, between 2026-12-03 and 2026-12-16) stored hours — one 66 h — for sessions that ran minutes. Compare with
   `ended_at - started_at` and cap at the real elapsed time (what the report did). Likely
   a timestamp bug in the WebRTC recorder; not yet investigated.
2. **Zero-duration / empty files exist** (aborted starts: the file is created at start).
   Decide whether to count them; say which you chose.
3. **Time zones.** The server clock is **UTC**. The clinic is **Asia/Tehran** (UTC+3:30,
   no daylight saving). Convert before grouping by day or hour, or recordings after
   20:30 land on the wrong day. Clinic hours are roughly 06:45–20:50 local.
4. **Shamsi (Jalali) dates.** `jdatetime` was not installed; the report used a small
   Gregorian→Jalali conversion. Today is shown as 1405/09/26 for 2026-12-17.
5. **Which users to count.** The clinic account is `masoud.clinic`. Other accounts are
   developer/test accounts. Ask the user which to exclude rather than guessing.
6. **Windows + Git Bash:** `/tmp` in Git Bash and `/tmp` seen by Windows Python are
   different folders. Use `cygpath -m` paths when handing files to Python.

## Fast way to get statistics (no video download)

Never copy the videos to your machine for counting — they total ~47 GB.

```bash
# 1. metadata only (a few hundred KB)
ssh noormind-iran 'cd /home/fati/noormind/polyp-detection/backend/data; \
  tar cf - $(find recordings recordings_archive -name "*.json")' | tar xf - -C <empty dir>

# 2. real sizes, following symlinks (-L)
ssh noormind-iran 'cd /home/fati/noormind/polyp-detection/backend/data/recordings; \
  find -L . -type f ! -name "*.json" -printf "%s %p\n"'
```

Join sizes to metadata by `<recording_id>`. Everything is read-only; nothing needs sudo.
The report (`documents/recordings-report.md`, if present; last regenerated 2026-12-23,
covering 2026-12-02 → 2026-12-22) was made exactly this way; its generator script was a
throwaway and is not in the repo. Any `recordings-report.pdf` next to it is an older
2026-12-17 version and is not kept up to date.

## Finding the videos in a date / weekday / time range

To list the videos recorded in a range (e.g. "Sun–Wed, 13:00–16:00, this month"),
filter on the **metadata**, not on file dates: a file's modification time is when it was
last written or moved to the archive, not when the procedure happened.

Rules for the filter:

- Use `started_at` (Unix seconds, UTC) converted to **Tehran time** (UTC+3:30, no DST).
  Filter on the Tehran date, weekday and hour, never on the UTC ones.
- Iranian week: Shanbe = Sat … Jomee = Fri. In Python `weekday()` Mon=0 … Sun=6,
  so Sun–Wed is `{6, 0, 1, 2}`.
- "Inside 13:00–16:00" here means the recording **starts** at 13:00–15:59. On the
  2026-12 data, "still running at some point in the window" gave the same result;
  re-check if you need the other definition.
- Cap the duration (trap 1 above), and use a size that follows the symlink (`os.stat`,
  `stat -L`), or archived videos count as ~0 bytes.
- The video path is the json path with `ext` from the json (stored with or without a
  leading dot: strip it).

Ready-to-run, read-only, runs **on the server** (nothing is downloaded). Save it locally
(outside the repo), edit the four settings at the top, then
`ssh noormind-iran python3 - < filter.py`:

```python
# Filter recordings by date / weekday / hour. Runs ON the server, reads metadata only.
import json, glob, os, datetime as dt
TZ = dt.timezone(dt.timedelta(hours=3, minutes=30))        # Tehran, no DST
FROM, TO = dt.date(2026, 12, 2), dt.date(2026, 12, 31)      # inclusive, Tehran dates
DAYS = {6, 0, 1, 2}             # Python weekday: Mon=0 … Sun=6  -> here Sun–Wed
HOURS = (13, 16)                # start hour >= 13 and < 16; None = any time
USERS = {"masoud.clinic"}       # None = every account
os.chdir("/home/fati/noormind/polyp-detection/backend/data")
n = secs = size = 0
rows = []
for f in glob.glob("recordings/*/*.json"):
    m = json.load(open(f))
    if not m.get("started_at") or (USERS and m.get("user") not in USERS):
        continue
    st = dt.datetime.fromtimestamp(m["started_at"], TZ)
    if not (FROM <= st.date() <= TO and st.weekday() in DAYS):
        continue
    if HOURS and not HOURS[0] <= st.hour < HOURS[1]:
        continue
    d = (m.get("duration_ms") or 0) / 1000                  # cap the known-bad durations
    end = m.get("ended_at") or m.get("updated_at")
    if end:
        d = min(d, max(0, end - m["started_at"]))
    v = f[:-5] + "." + m.get("ext", "webm").lstrip(".")
    b = os.stat(v).st_size if os.path.exists(v) else 0       # os.stat follows the symlink
    n, secs, size = n + 1, secs + d, size + b
    rows.append(f"{st:%Y-%m-%d %a %H:%M}  {d/60:6.1f} min  {b/1e6:8.1f} MB  {v}")
print(*sorted(rows), sep="\n")
print(f"{n} videos, {secs/3600:.2f} h, {size/1e9:.2f} GB")
```

It prints one line per video (Tehran start time, length, size, path) and a total.
Checked 2026-12-23 with the settings shown: 57 videos, 5.98 h, 10.42 GB, which matches
the report's "Sunday–Wednesday, 13:00–16:00 window" section. Add `recordings_archive/*/*.json`
to the glob if you also want the old test sessions.

To then *use* the selected videos, keep them on the server: read them through the paths
printed (they work through the symlink), or copy them to a folder on the NFS
(`cp -L`, so you copy the video and not the link). Don't download them (see "Rules").

## Rules

- **Privacy:** don't copy videos off the server, upload them to outside services, or put
  them in a commit. Stray `*.webm` files in the repo root are untracked downloads — leave
  them out of commits.
- **Don't interrupt the live app.** The backend (`polyp-backend`) is used in clinic hours;
  anything that restarts it, or that fills the disk below 2 GB, stops recording. Prefer
  changes that need no restart (as the symlink move did).
- Never delete recordings or the archive without the user's explicit say-so; moving is
  reversible (copy back + replace the symlink), deleting is not.
- Change the schedule through `deploy/systemd/` in git, then `git pull` + `cp` +
  `daemon-reload` on the server (steps in `deploy/systemd/README.md`) — not by editing
  `/etc/systemd/system/` by hand.
