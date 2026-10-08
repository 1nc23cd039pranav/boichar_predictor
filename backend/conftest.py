"""conftest.py - shared pytest fixtures and configuration."""
import sys
from pathlib import Path

# Make sure the backend app package is importable
sys.path.insert(0, str(Path(__file__).resolve().parent))
