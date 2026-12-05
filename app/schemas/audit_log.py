from pydantic import BaseModel, Field


class AuditLogRead(BaseModel):
    """Admin-facing audit log row."""

    id: int
    created_at: str
    action: str
    resource_type: str
    resource_id: int = 0
    actor_id: int = 0
    actor_email: str = ""
    summary: str = ""
    metadata: dict = Field(default_factory=dict)
    ip_address: str = ""
