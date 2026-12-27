"""Persistent data is kept beside the package, independently of the working directory."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "models"
