import json

import numpy as np
import pytest

from kinemetra import cli_commands
from kinemetra.cli import main
from kinemetra.tracking.tracker import Track

from test_cli_angles import cached_video  # noqa: F401  (fixture)


def _write_track(converted):
    n = 50
    tr = Track(np.tile([0, 0, 128, 96], (n, 1)).astype(float), np.ones(n, dtype=np.int8), 0)
    converted.with_suffix(".track.json").write_text(json.dumps(tr.to_dict()))


@pytest.fixture
def calls(monkeypatch):
    log = []
    monkeypatch.setattr(cli_commands, "cmd_track", lambda a: log.append("track") or 0)
    monkeypatch.setattr(cli_commands, "cmd_pose", lambda a: log.append("pose") or 0)
    return log


def test_everything_cached_skips_track_and_pose(cached_video, calls, capsys):  # noqa: F811
    src, converted = cached_video
    _write_track(converted)
    assert main(["analyze", str(src), "--preset", "squat"]) == 0
    assert calls == [] and "knee" in capsys.readouterr().out


def test_missing_track_runs_track_then_pose(cached_video, calls):  # noqa: F811
    src, _ = cached_video
    assert main(["analyze", str(src), "--preset", "squat"]) == 0
    assert calls == ["track", "pose"]


def test_repose_only(cached_video, calls):  # noqa: F811
    src, converted = cached_video
    _write_track(converted)
    assert main(["analyze", str(src), "--preset", "squat", "--repose"]) == 0
    assert calls == ["pose"]
