"""Smoke test M0: import del pacchetto e CLI vuota."""

import importlib
import shutil
import subprocess

import pytest

import kinemetra
from kinemetra.cli import main

SUBPACKAGES = [
    "ingest", "tracking", "pose", "pose.base", "pose.rtmpose", "pose.mediapipe",
    "pose.skeleton", "processing", "angles", "presets", "io", "ui", "export",
]


def test_version():
    assert kinemetra.__version__


@pytest.mark.parametrize("name", SUBPACKAGES)
def test_import_subpackages(name):
    importlib.import_module(f"kinemetra.{name}")


def test_cli_help(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    assert "kinemetra" in capsys.readouterr().out


def test_cli_version(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert kinemetra.__version__ in capsys.readouterr().out


def test_cli_no_args_ok():
    assert main([]) == 0


@pytest.mark.skipif(shutil.which("kinemetra") is None, reason="pacchetto non installato")
def test_entry_point_installed():
    out = subprocess.run(["kinemetra", "--version"], capture_output=True, text=True, check=True)
    assert kinemetra.__version__ in out.stdout
