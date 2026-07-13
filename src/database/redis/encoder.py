import datetime as dt
import json
from dataclasses import asdict, is_dataclass
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class CustomEncoder(json.JSONEncoder):
    """JSON-кодировщик для типов, не поддерживаемых стандартным json.

    Поддерживает: UUID, datetime/date, Pydantic BaseModel, dataclass, set.
    """

    def default(self, obj: Any) -> Any:
        if isinstance(obj, UUID):
            return str(obj)

        if isinstance(obj, dt.datetime | dt.date):
            return obj.isoformat()

        if isinstance(obj, BaseModel):
            return obj.model_dump(mode="json")

        if is_dataclass(obj) and not isinstance(obj, type):
            return asdict(obj)

        if isinstance(obj, set):
            return list(obj)

        return super().default(obj)
