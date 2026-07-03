from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def root_dir() -> Path:
    return Path(__file__).resolve().parents[1]


@pytest.fixture
def dsp_fund() -> dict:
    return {
        "id": "dsp-multicap-fund",
        "name": "DSP Multicap Fund",
        "aliases": [
            "DSP Multicap",
            "DSP Multicap Direct Growth",
            "DSP Multi Cap Fund",
        ],
        "sourceType": "groww",
        "sourceUrl": "https://groww.in/mutual-funds/dsp-multicap-fund-direct-growth",
        "status": "active",
    }


class MockResponse:
    def __init__(self, status_code: int = 200, text: str = "", payload=None):
        self.status_code = status_code
        self.text = text
        self._payload = payload
        self.is_success = 200 <= status_code < 300

    def json(self):
        return self._payload

