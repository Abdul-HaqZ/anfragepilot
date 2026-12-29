import os
import sys
import tempfile
from pathlib import Path

# Isolated test DB before app imports.
_tmp = tempfile.mkdtemp(prefix="anfragepilot-test-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ.pop("ANFRAGEPILOT_SEED_SAMPLES", None)
os.environ.pop("ANFRAGEPILOT_OLLAMA_URL", None)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine, init_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def db():
    init_db()
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)


@pytest.fixture()
def client(db):
    with TestClient(app) as c:
        yield c
