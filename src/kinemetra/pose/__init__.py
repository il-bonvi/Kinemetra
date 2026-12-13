"""Pose: PoseBackend, adattatori ai modelli e scheletro canonico."""

from kinemetra.pose.base import PoseBackend
from kinemetra.pose.run import estimate_video
from kinemetra.pose.skeleton import INDEX, N_POINTS, NAMES

__all__ = ["INDEX", "N_POINTS", "NAMES", "PoseBackend", "estimate_video"]
