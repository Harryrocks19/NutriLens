from pydantic import BaseModel, Field


class ComponentHealth(BaseModel):
    status: str = Field(..., description="ok | warning | critical | unavailable | unknown")
    details: dict | None = None


class HealthSchema(BaseModel):
    status: str
    version: str
    database: str
    components: dict[str, dict] | None = None
