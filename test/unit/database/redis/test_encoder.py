from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass
from uuid import UUID

from pydantic import BaseModel

from src.database.redis.encoder import CustomEncoder


class _Payload(BaseModel):
    name: str


@dataclass
class _Record:
    count: int


def test_custom_encoder_serializes_supported_data_types() -> None:
    payload = {
        "uuid": UUID("12345678-1234-5678-1234-567812345678"),
        "date": dt.date(2026, 7, 4),
        "datetime": dt.datetime(2026, 7, 4, 12, 30, tzinfo=dt.UTC),
        "model": _Payload(name="pet"),
        "record": _Record(count=2),
        "tags": {"cached"},
    }

    decoded = json.loads(json.dumps(payload, cls=CustomEncoder))

    assert decoded == {
        "uuid": "12345678-1234-5678-1234-567812345678",
        "date": "2026-07-04",
        "datetime": "2026-07-04T12:30:00+00:00",
        "model": {"name": "pet"},
        "record": {"count": 2},
        "tags": ["cached"],
    }
