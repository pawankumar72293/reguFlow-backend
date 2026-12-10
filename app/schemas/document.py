
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class DocumentResponse(BaseModel):
    id: int
    organization_id: int
    uploaded_by_user_id: int
    title: str
    original_filename: str
    mime_type: str
    file_size: int
    checksum: str
    status: str
    created_at: datetime
    extraction_report: dict | None = None

    model_config = ConfigDict(from_attributes=True)


class DocumentStatusResponse(BaseModel):
    document_id: int
    status: str


class DocumentVersionResponse(BaseModel):
    id: int
    document_id: int
    version_number: int
    file_size: int
    checksum: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
