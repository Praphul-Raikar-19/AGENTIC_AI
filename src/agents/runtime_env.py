"""Configure safe project-local storage paths before importing CrewAI or Matplotlib."""

from __future__ import annotations

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
STORAGE_DIR = ROOT_DIR / "data" / "runtime" / "app_storage"
MPL_DIR = ROOT_DIR / "data" / "runtime" / "matplotlib"


def configure_runtime_env() -> None:
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    MPL_DIR.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("LOCALAPPDATA", str(STORAGE_DIR))
    os.environ.setdefault("APPDATA", str(STORAGE_DIR))
    os.environ.setdefault("CREWAI_STORAGE_DIR", str(STORAGE_DIR))
    os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")
    os.environ.setdefault("OTEL_SDK_DISABLED", "true")
    os.environ.setdefault("OTEL_INSTRUMENTATION_A2A_SDK_ENABLED", "false")
    os.environ.setdefault("MPLCONFIGDIR", str(MPL_DIR))
