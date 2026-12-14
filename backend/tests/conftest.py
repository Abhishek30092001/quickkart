import os
import sys
from pathlib import Path

# Test config must be set BEFORE the app is imported.
os.environ["DATABASE_URL"] = "sqlite://"            # in-memory
os.environ["REFRESH_INTERVAL_MINUTES"] = "0"
os.environ["SEED_DEMO_DATA"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool


@pytest.fixture()
def client():
    from app import db as dbmod
    from app.db import Base
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    # fresh shared in-memory DB per test
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    dbmod.engine = engine
    dbmod.SessionLocal.configure(bind=engine)
    import app.main as main
    main.engine = engine
    Base.metadata.create_all(engine)
    with TestClient(main.app) as c:
        yield c


def login(client, email, password="Password@123"):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture()
def customer(client):
    return login(client, "customer@bpower-demo.com")


@pytest.fixture()
def admin(client):
    return login(client, "admin@bpower-demo.com")


@pytest.fixture()
def techhub(client):
    return login(client, "techhub@bpower-demo.com")


@pytest.fixture()
def urban(client):
    return login(client, "urbanstyle@bpower-demo.com")
