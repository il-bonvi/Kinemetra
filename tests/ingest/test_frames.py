import numpy as np
import pytest

pytest.importorskip("cv2")

from kinemetra.ingest import ingest
from kinemetra.ingest.frames import FrameReader, iter_frames

from conftest import needs_ffmpeg


@needs_ffmpeg
def test_frame_reader_random_access_matches_sequential(cfr_clip):
    path = ingest(cfr_clip).path
    ref = list(iter_frames(path))
    reader = FrameReader(path)
    try:
        for i in (0, 1, 2, 9, 3, 24, 10, 11, 0):
            assert np.array_equal(reader.read(i), ref[i]), i
        assert reader.read(25) is None
    finally:
        reader.close()
