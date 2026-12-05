from pydantic import BaseModel, Field


class AuditLogRead(BaseModel):
    """Admin-facing audit log row."""

    id: str
    created_at: str
    action: str
    resource_type: str
    resource_id: str = ""
    actor_id: str = ""
    actor_email: str = ""
    summary: str = ""
    metadata: dict = Field(default_factory=dict)
    ip_address: str = ""
