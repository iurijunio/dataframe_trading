"""Isolated database fixture for the portfolio tests."""

from __future__ import annotations

import pytest

from core import db_manager as db


@pytest.fixture
def banco(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.duckdb")
    with db.connect() as con:
        db.init_schema(con)
    return tmp_path
