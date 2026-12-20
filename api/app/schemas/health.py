from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    environment: str
    database: Literal["ok", "error"]
    storage_driver: Literal["local", "s3"]
    rate_limiter: str
    cache: str
