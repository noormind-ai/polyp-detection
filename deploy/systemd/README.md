# systemd units (noormind-iran)

Source of truth for the server's scheduled jobs. systemd reads them from
`/etc/systemd/system/`, so after `git pull` on the server, install with:

    sudo cp deploy/systemd/polyp-video-archive.* /etc/systemd/system/
    sudo systemctl daemon-reload
    sudo systemctl enable --now polyp-video-archive.timer

Edit the file here, commit, pull, re-run the `cp` + `daemon-reload` — never edit
`/etc/systemd/system/` by hand, or the repo and the server drift apart.

| Unit | What it does |
|---|---|
| `polyp-video-archive.timer/.service` | 23:30 Tehran nightly: moves finished recordings to `/mnt/noormind` (see `tools/move_videos_to_archive.py`). |

Not yet tracked here (installed by hand earlier): `polyp-backend`,
`polyp-frontend`, `polyp-spectate-tail`, `polyp-feedback-backup`.
