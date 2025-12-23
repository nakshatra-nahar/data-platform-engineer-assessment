# tests/conftest.py
# Pytest configuration - adds project root to Python path

import sys
from pathlib import Path

# Add project root to Python path so 'src' imports work
project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root))

