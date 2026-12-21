import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SUBSIDYSAATHI_AI_OFFLINE", "1")
for _k in ("FIREBASE_SERVICE_ACCOUNT", "FIREBASE_WEB_CONFIG", "SECRET_KEY"):
    os.environ.pop(_k, None)


class FakeSnap:
    def __init__(self, i, d):
        self.id, self._d = i, d
        self.exists = d is not None

    def to_dict(self):
        return dict(self._d) if self._d is not None else None


class FakeDoc:
    def __init__(self, db, path):
        self.db, self.path = db, path

    def collection(self, name):
        return FakeCol(self.db, self.path + (name,))

    def get(self):
        return FakeSnap(self.path[-1], self.db.get(self.path))

    def set(self, data):
        self.db[self.path] = dict(data)

    def delete(self):
        self.db.pop(self.path, None)


class FakeCol:
    def __init__(self, db, path):
        self.db, self.path = db, path

    def document(self, i):
        return FakeDoc(self.db, self.path + (i,))

    def stream(self):
        n = len(self.path)
        return [FakeSnap(p[-1], d) for p, d in list(self.db.items()) if len(p) == n + 1 and p[:n] == self.path]


class FakeFirestore:
    """Just enough of google.cloud.firestore.Client for the store."""

    def __init__(self):
        self.data = {}

    def collection(self, name):
        return FakeCol(self.data, (name,))



@pytest.fixture()
def app(tmp_path):
    from subsidysaathi import create_app
    from subsidysaathi.guard import UsageGuard

    return create_app({"TESTING": True, "DB_PATH": str(tmp_path / "t.db"),
                       "GUARD": UsageGuard(limits={"ai": 3, "pdf": 5, "feedback": 5}, daily={"cloud_text": 10})})


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def scripted_ai(monkeypatch):
    """Turn the AI on, with Pollinations replaced by a function that returns `reply`."""
    from subsidysaathi import config, llm

    monkeypatch.setattr(config, "ai_offline", lambda: False)
    calls = []
    state = {"reply": ""}

    def fake(system, user, max_tokens, transport=None):
        calls.append({"system": system, "user": user})
        if isinstance(state["reply"], Exception):
            raise state["reply"]
        return state["reply"]

    monkeypatch.setitem(llm.PROVIDERS, "pollinations", fake)
    for name in ("cloudflare", "groq", "gemini"):
        monkeypatch.setitem(llm.PROVIDERS, name, lambda *a, **k: (_ for _ in ()).throw(llm.Skip("off")))
    state["calls"] = calls
    return state
