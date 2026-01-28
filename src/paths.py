from __future__ import annotations

from pathlib import Path

# Stable project root regardless of current working directory.
# src/paths.py -> parents[0]=src, parents[1]=project root
PROJECT_ROOT = Path(__file__).resolve().parents[1]

