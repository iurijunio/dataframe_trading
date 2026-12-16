"""Isolated database fixture for the portfolio tests."""

from __future__ import annotations

import pytest

from core import db_manager


@pytest.fixture
def banco(tmp_path, monkeypatch):
    monkeypatch.setattr(db_manager, "DB_PATH", tmp_path / "t.duckdb")
    with db_manager.connect() as con:
        db_manager.init_schema(con)
    return tmp_path
