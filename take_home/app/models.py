from datetime import date, datetime

from pydantic import BaseModel, Field


class App(BaseModel):
    """Model representing an app record from Databricks."""

    app_date: date
    app_id: str
    name: str
    category: str
    is_featured: bool
    is_premium: bool
    zap_usage_count: int
    popularity: int = Field(alias="populartity")  # Note: matches column name typo
    request_count: int
    days_since_last_update: int
    ingestion_ts: datetime

    class Config:
        populate_by_name = True


class TopAppResponse(BaseModel):
    """Response model for top apps by usage."""

    app_id: str
    name: str
    category: str
    zap_usage_count: int
    popularity: int
    is_premium: bool
    is_featured: bool


class RecentlyUpdatedAppResponse(BaseModel):
    """Response model for recently updated apps."""

    app_id: str
    name: str
    category: str
    days_since_last_update: int
    is_premium: bool
    is_featured: bool


class AppCountsResponse(BaseModel):
    """Response model for premium vs featured app counts."""

    total_apps: int
    premium_count: int
    featured_count: int
    premium_and_featured_count: int
    premium_only_count: int
    featured_only_count: int
    neither_count: int


class PaginatedResponse(BaseModel):
    """Generic paginated response wrapper."""

    data: list
    total: int
    limit: int
    offset: int
