import os
import importlib
import sys

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    upload_dir = tmp_path / "uploads"
    data_dir = tmp_path / "data"
    upload_dir.mkdir()
    data_dir.mkdir()

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("MAX_UPLOAD_MB", "20")
    monkeypatch.setenv("AI_API_KEY", "")
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173")

    # Remove app modules to get clean imports
    for mod in list(sys.modules.keys()):
        if mod == "app" or mod.startswith("app."):
            sys.modules.pop(mod, None)

    import app.core.database as database
    database.Base.metadata.clear()
    try:
        database.Base.registry.dispose()
    except Exception:
        pass

    from fastapi.testclient import TestClient as TC
    import app.main as main
    with TC(main.app) as c:
        yield c
