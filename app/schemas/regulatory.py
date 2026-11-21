
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict, HttpUrl

class RegulatorCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    code: str = Field(min_length=2, max_length=50)
    country: str = Field(min_length=2, max_length=100)
    website_url: HttpUrl | None = None
    description: str | None = None

class RegulatorResponse(BaseModel):
    id: int
    name: str
    code: str
    country: str
    website_url: str | None
    description: str | None
    is_active: bool

    model_config = ConfigDict(from_attributes=True)

class SourceCreate(BaseModel):
    regulator_id: int
    name: str = Field(min_length=2, max_length=200)
    source_type: str = Field(
        pattern="^(website|rss|api|pdf)$"
    )
    source_url: HttpUrl

class SourceResponse(BaseModel):
    id: int
    regulator_id: int
    name: str
    source_type: str
    source_url: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)

class RegulatoryUpdateCreate(BaseModel):
    regulator_id: int
    source_id: int | None = None
    external_id: str | None = None
    title: str = Field(min_length=3, max_length=300)
    summary: str | None = None
    content_text: str | None = None
    update_type: str = Field(
        pattern="^(new_rule|amendment|guidance|consultation|notice)$"
    )
    source_url: HttpUrl
    published_at: datetime | None = None
    effective_at: datetime | None = None

class RegulatoryUpdateResponse(BaseModel):
    id: int
    regulator_id: int
    source_id: int | None
    external_id: str | None
    title: str
    summary: str | None
    update_type: str
    status: str
    source_url: str
    published_at: datetime | None
    effective_at: datetime | None

    model_config = ConfigDict(from_attributes=True)