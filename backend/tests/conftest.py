import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["DB_PATH"] = str(Path(tempfile.mkdtemp()) / "test.db")
os.environ.pop("FIREBASE_PROJECT_ID", None)
os.environ.pop("TMDB_API_KEY", None)
os.environ.pop("TMDB_READ_TOKEN", None)


@pytest.fixture(scope="session")
def engine():
    from app.engine import Engine
    return Engine()


@pytest.fixture(scope="session")
def client(engine):
    from app import create_app
    return create_app(engine).test_client()
