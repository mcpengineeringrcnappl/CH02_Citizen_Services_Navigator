import os
import uuid

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo
from fastapi.testclient import TestClient

from app.api import create_app


@pytest.fixture
def database_url():
    dsn = os.environ.get("TEST_DATABASE_URL") or os.environ["DATABASE_URL"]
    schema = f"test_{uuid.uuid4().hex}"
    with psycopg.connect(dsn, autocommit=True) as db:
        db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    try:
        yield make_conninfo(dsn, options=f"-csearch_path={schema}")
    finally:
        with psycopg.connect(dsn, autocommit=True) as db:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


@pytest.fixture
def client(database_url):
    with TestClient(create_app(database_url)) as client:
        client.headers["X-Requested-With"] = "civic"
        assert client.post("/api/v1/session", json={"identity": "alex"}).status_code == 200
        yield client
