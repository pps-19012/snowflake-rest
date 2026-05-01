"""Tests for optional Pydantic row mapping."""

import pytest

pydantic = pytest.importorskip("pydantic")

from snowflake_rest.row_mapping import map_row, map_rows


class UserModel(pydantic.BaseModel):
    ID: int
    NAME: str


def test_map_row_pydantic_model(monkeypatch):
    calls = []
    original_model_validate = UserModel.model_validate

    def model_validate_spy(obj, *args, **kwargs):
        calls.append(obj)
        return original_model_validate(obj, *args, **kwargs)

    monkeypatch.setattr(UserModel, "model_validate", model_validate_spy)

    user = map_row({"ID": 42, "NAME": "Alice"}, UserModel)

    assert isinstance(user, UserModel)
    assert user.ID == 42
    assert user.NAME == "Alice"
    assert calls == [{"ID": 42, "NAME": "Alice"}]


def test_map_rows_pydantic_model():
    rows = map_rows(
        [
            {"ID": 1, "NAME": "Alice"},
            {"ID": 2, "NAME": "Bob"},
        ],
        UserModel,
    )

    assert [row.NAME for row in rows] == ["Alice", "Bob"]
