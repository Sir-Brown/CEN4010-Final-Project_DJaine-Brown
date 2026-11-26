from datetime import datetime

import pytest

from app import clock, create_app, db, seed
from app.notify import StubNotifier

FROZEN = datetime(2026, 12, 1, 9, 0, 0)


@pytest.fixture(autouse=True)
def frozen_clock():
    clock.freeze(FROZEN)
    yield
    clock.unfreeze()


@pytest.fixture
def conn(tmp_path):
    c = db.connect(str(tmp_path / "t.db"))
    db.init_db(c)
    seed.seed_users(c, "test-pass")
    yield c
    c.close()


@pytest.fixture
def data(conn):
    return seed.seed_sample_data(conn)


@pytest.fixture
def U(conn):
    from app import store
    return lambda name: store.get_user(conn, name)


@pytest.fixture
def SRC():
    return lambda channel="email": {"channel": channel, "timestamp": "2026-12-01T08:30:00",
                                    "reference": "test"}


@pytest.fixture
def app(tmp_path):
    a = create_app({"DATABASE": str(tmp_path / "web.db"), "TESTING": True, "SECRET_KEY": "x"})
    with a.app_context():
        c = a.get_conn()
        seed.seed_users(c, "test-pass")
        seed.seed_sample_data(c)
    return a


@pytest.fixture
def notifier():
    return StubNotifier()
