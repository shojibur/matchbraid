from __future__ import annotations

import copy
import json
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from matchbraid.config import Settings
from matchbraid.main import create_app

FIXTURES = Path(__file__).parent / "fixtures" / "synthetic"
EXAMPLE_NAMES = ("lol_pick_ban_explorer", "fearless_draft", "valorant_map_performance", "ai_generated_custom")


def load_example(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
    return data


@pytest.fixture
def example() -> Callable[[str], dict[str, Any]]:
    def _load(name: str) -> dict[str, Any]:
        return copy.deepcopy(load_example(name))

    return _load


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings.from_env({"MATCHBRAID_APP_DB": str(tmp_path / "app" / "matchbraid.sqlite")})


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings), base_url="http://127.0.0.1", raise_server_exceptions=False) as test_client:
        yield test_client
