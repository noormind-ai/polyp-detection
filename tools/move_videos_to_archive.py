#!/usr/bin/env python3
"""Move finished recorded videos from the server's local disk to the NFS archive.

Why: the local disk is small (~156 GB) and recordings are ~4 GB per working
day. /mnt/noormind is a 4 TB network mount. Moving the video files there keeps
the disk above the 2 GB floor at which the recorder refuses to start.

How it stays invisible to the app: the video is copied to the archive, checked
(size + SHA-256), and only then is its old path atomically replaced by a
symlink to the archived copy. backend/routes/recordings.py keeps reading
`recordings/<case>/<id>.webm` exactly as before; nothing is restarted. The small
`.json` metadata files stay local.

Safety rules (each one is a failure that would otherwise be silent):
  * Refuses to run unless the archive is a real mount. If the NFS mount drops,
    /mnt/noormind is just an empty folder on the local disk, and copying into
    it would fill the very disk we are trying to protect.
  * Skips any file or metadata touched in the last --min-age-hours (default 1),
    so a recording still being written is never moved.
  * Only deletes the local original via the symlink swap, after verification.
  * One run at a time (lock file).

Default is a dry run. Pass --run to move files.

    python3 tools/move_videos_to_archive.py            # dry run
    python3 tools/move_videos_to_archive.py --run      # do it
"""
import argparse
import fcntl
import glob
import hashlib
import json
import os
import shutil
import sys
import time

BASE = "/home/fati/noormind/polyp-detection/backend/data"
MOUNT = "/mnt/noormind"
DEST = f"{MOUNT}/polyp-recordings"
LOCK = "/tmp/move_videos_to_archive.lock"
FOLDERS = ("recordings", "recordings_archive")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(8 << 20), b""):
            h.update(block)
    return h.hexdigest()


def find_candidates(cutoff):
    todo, kept = [], 0
    for folder in FOLDERS:
        for meta_path in sorted(glob.glob(f"{BASE}/{folder}/*/*.json")):
            try:
                meta = json.load(open(meta_path, encoding="utf-8"))
            except (OSError, ValueError):
                kept += 1
                continue
            video = meta_path[:-5] + meta.get("ext", ".webm")
            if not os.path.isfile(video) or os.path.islink(video):
                continue  # missing, or already archived
            st = os.stat(video)
            if st.st_size == 0 or st.st_mtime > cutoff or meta.get("updated_at", 0) > cutoff:
                kept += 1
                continue
            todo.append((folder, video, st.st_size))
    return todo, kept


def move_one(folder, video, size, cutoff):
    dst = f"{DEST}/{folder}/{os.path.relpath(video, f'{BASE}/{folder}')}"
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".part"
    try:
        shutil.copyfile(video, tmp)
        st = os.stat(video)
        if (os.path.getsize(tmp) != size or st.st_size != size or st.st_mtime > cutoff
                or sha256(video) != sha256(tmp)):
            print(f"SKIP (changed or failed verify): {video}", flush=True)
            os.remove(tmp)
            return 0
        os.rename(tmp, dst)
        link = video + ".lnk"
        if os.path.lexists(link):
            os.remove(link)
        os.symlink(dst, link)
        os.replace(link, video)  # atomic: readers never see a missing file
        return size
    except Exception as exc:  # keep going; the original is still in place
        print(f"ERROR {video}: {exc}", flush=True)
        try:
            os.remove(tmp)
        except OSError:
            pass
        return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", action="store_true", help="really move (default: dry run)")
    ap.add_argument("--min-age-hours", type=float, default=1.0,
                    help="leave files modified more recently than this (default 1)")
    args = ap.parse_args()

    lock = open(LOCK, "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("another run is in progress; exiting")
        return 0

    if not os.path.ismount(MOUNT):
        print(f"ABORT: {MOUNT} is not mounted; refusing to write to the local disk", file=sys.stderr)
        return 2

    cutoff = time.time() - args.min_age_hours * 3600
    todo, kept = find_candidates(cutoff)
    total = sum(s for *_, s in todo)
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} candidates: {len(todo)} files, "
          f"{total / 1e9:.2f} GB; kept local: {kept}", flush=True)
    if not args.run or not todo:
        return 0

    free = shutil.disk_usage(MOUNT).free
    if free < total * 1.2:
        print(f"ABORT: archive has {free / 1e9:.0f} GB free, need {total * 1.2 / 1e9:.0f} GB", file=sys.stderr)
        return 3

    moved = count = 0
    for folder, video, size in todo:
        got = move_one(folder, video, size, cutoff)
        if got:
            moved += got
            count += 1
    print(f"moved {count}/{len(todo)} files, {moved / 1e9:.2f} GB", flush=True)
    return 0 if count == len(todo) else 1


if __name__ == "__main__":
    sys.exit(main())
