from pydantic import BaseModel

from app.core.config import AppMode


class HealthOut(BaseModel):
    name: str
    version: str
    mode: AppMode
