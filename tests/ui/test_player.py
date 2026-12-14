import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("cv2")

from PySide6.QtWidgets import QApplication

from kinemetra.ui.player import PlayerController
from kinemetra.ui.prefetch import Prefetch

from conftest import needs_ffmpeg


@needs_ffmpeg
def test_prefetch_returns_ordered_latest_frames(clip):
    pf = Prefetch(clip, 5, 20)
    try:
        seen, t0 = [], time.time()
        while time.time() - t0 < 3 and (not seen or seen[-1] < 20):
            got = pf.latest(20)
            if got:
                seen.append(got[0])
            time.sleep(0.005)
        assert seen and seen[-1] == 20 and seen == sorted(seen) and seen[0] >= 5
    finally:
        pf.stop()


@needs_ffmpeg
def test_playback_advances_stops_at_end_and_loops(clip):
    app = QApplication.instance() or QApplication([])
    p = PlayerController()
    p.load(clip, 25.0, 50)
    got = []
    p.frame_changed.connect(lambda i, f: got.append(i))
    p.set_speed(4.0)
    p.play()
    t0 = time.time()
    while p.playing and time.time() - t0 < 5:
        app.processEvents()
        time.sleep(0.002)
    assert not p.playing and p.index == 49 and got == sorted(got) and got[-1] == 49
    p.loop = (10, 20)
    p.seek(10)
    n0 = len(got)
    p.play()
    t0 = time.time()
    while time.time() - t0 < 1.2:
        app.processEvents()
        time.sleep(0.002)
    p.pause()
    assert len(got) > n0 and all(10 <= i <= 20 for i in got[n0:])
    p.close()
