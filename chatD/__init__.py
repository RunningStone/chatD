"""Voice Agent - Local voice assistant powered by Qwen3-Omni."""

__version__ = "0.1.0"
__author__ = "Voice Agent Team"
__description__ = "A local voice assistant powered by Qwen3-Omni"

from . import audio, core, infrastructure

__all__ = [
    "audio",
    "core",
    "infrastructure",
    "__version__",
    "__author__",
    "__description__",
]
