"""Ingest: probe ffmpeg, conversione a frame rate costante, taglio dei clip."""

from kinemetra.ingest.convert import IngestResult, ingest, is_working
from kinemetra.ingest.ffmpeg import FFmpegError
from kinemetra.ingest.probe import VideoInfo, probe
from kinemetra.ingest.trim import trim

__all__ = ["FFmpegError", "IngestResult", "VideoInfo", "ingest", "is_working", "probe", "trim"]
