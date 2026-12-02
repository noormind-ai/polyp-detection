"""tools/spectate_tail.py reads a fragmented MP4 that is still being written,
using the same muxer options as backend/services/webrtc_recorder.py."""
from fractions import Fraction

import numpy as np
import pytest

av = pytest.importorskip("av")

from tools import spectate_tail as t  # noqa: E402


def write_fmp4(path, n_frames, gop=10):
    c = av.open(str(path), mode="w", format="mp4",
                options={"movflags": "frag_keyframe+empty_moov+default_base_moof"})
    s = c.add_stream("libx264", rate=30)
    s.width, s.height, s.pix_fmt = 320, 240, "yuv420p"
    s.time_base = Fraction(1, 1000)
    s.codec_context.time_base = Fraction(1, 1000)
    s.options = {"preset": "veryfast", "g": str(gop)}
    for i in range(n_frames):
        img = np.full((240, 320, 3), (i * 7) % 255, dtype=np.uint8)
        fr = av.VideoFrame.from_ndarray(img, format="bgr24")
        fr.pts = i * 33
        fr.time_base = Fraction(1, 1000)
        for p in s.encode(fr):
            c.mux(p)
    for p in s.encode():
        c.mux(p)
    c.close()


def decodes(init, frag):
    """init + one fragment must be a playable MP4 on its own -- what the
    browser's MediaSource gets."""
    import io
    with av.open(io.BytesIO(init + frag), format="mp4") as c:
        return sum(1 for _ in c.decode(video=0))


def test_reads_complete_fragments_and_ignores_a_half_written_tail(tmp_path):
    full = tmp_path / "full.mp4"
    write_fmp4(full, 40)
    data = full.read_bytes()

    part = tmp_path / "part.mp4"
    part.write_bytes(data[: len(data) - 500])  # last fragment cut off
    r = t.FragmentReader(part, start_at_end=False)
    frags = r.new_fragments()
    assert len(frags) >= 2
    assert all(f[4:8] == b"moof" for f in frags)
    assert decodes(r.init, frags[0]) > 0

    # The rest of the file lands: exactly the missing fragment is read next.
    part.write_bytes(data)
    more = r.new_fragments()
    assert len(more) == 1
    assert decodes(r.init, more[0]) > 0
    assert r.new_fragments() == []


def test_joining_late_starts_at_the_newest_fragment(tmp_path):
    f = tmp_path / "a.mp4"
    write_fmp4(f, 40)
    assert len(t.FragmentReader(f).new_fragments()) == 1


def test_codec_string_comes_from_the_avcc_box(tmp_path):
    f = tmp_path / "a.mp4"
    write_fmp4(f, 12)
    r = t.FragmentReader(f)
    r.new_fragments()
    c = t.codec_string(r.init)
    assert c.startswith("avc1.") and len(c) == 11
    assert t.codec_string(b"no box here") == "avc1.640028"
