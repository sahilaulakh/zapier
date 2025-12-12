from fastapi import APIRouter, Depends, Query

from app.database import DatabricksClient, get_databricks_client
from app.models import (
    AppCountsResponse,
    PaginatedResponse,
    RecentlyUpdatedAppResponse,
    TopAppResponse,
)

router = APIRouter(prefix="/api/v1/apps", tags=["apps"])


@router.get("/top-by-usage", response_model=PaginatedResponse)
def get_top_apps_by_usage(
    limit: int = Query(default=10, ge=1, le=100, description="Number of apps to return"),
    offset: int = Query(default=0, ge=0, description="Offset for pagination"),
    category: str | None = Query(default=None, description="Filter by category"),
    db: DatabricksClient = Depends(get_databricks_client),
) -> PaginatedResponse:
    """Get top apps ranked by zap_usage_count."""
    table = db.full_table_name

    where_clause = ""
    if category:
        where_clause = f"WHERE category = '{category}'"

    count_query = f"""
        SELECT COUNT(*) as total
        FROM {table}
        {where_clause}
    """
    count_result = db.execute_query(count_query)
    total = count_result[0]["total"] if count_result else 0

    query = f"""
        SELECT
            app_id,
            name,
            category,
            zap_usage_count,
            populartity as popularity,
            is_premium,
            is_featured
        FROM {table}
        {where_clause}
        ORDER BY zap_usage_count DESC
        LIMIT {limit}
        OFFSET {offset}
    """
    results = db.execute_query(query)

    apps = [TopAppResponse(**row) for row in results]

    return PaginatedResponse(data=apps, total=total, limit=limit, offset=offset)


@router.get("/recently-updated", response_model=PaginatedResponse)
def get_recently_updated_apps(
    limit: int = Query(default=10, ge=1, le=100, description="Number of apps to return"),
    offset: int = Query(default=0, ge=0, description="Offset for pagination"),
    max_days: int | None = Query(
        default=None, description="Maximum days since last update"
    ),
    db: DatabricksClient = Depends(get_databricks_client),
) -> PaginatedResponse:
    """Get apps sorted by most recently updated (lowest days_since_last_update)."""
    table = db.full_table_name

    where_clause = ""
    if max_days is not None:
        where_clause = f"WHERE days_since_last_update <= {max_days}"

    count_query = f"""
        SELECT COUNT(*) as total
        FROM {table}
        {where_clause}
    """
    count_result = db.execute_query(count_query)
    total = count_result[0]["total"] if count_result else 0

    query = f"""
        SELECT
            app_id,
            name,
            category,
            days_since_last_update,
            is_premium,
            is_featured
        FROM {table}
        {where_clause}
        ORDER BY days_since_last_update ASC
        LIMIT {limit}
        OFFSET {offset}
    """
    results = db.execute_query(query)

    apps = [RecentlyUpdatedAppResponse(**row) for row in results]

    return PaginatedResponse(data=apps, total=total, limit=limit, offset=offset)


@router.get("/counts", response_model=AppCountsResponse)
def get_premium_featured_counts(
    category: str | None = Query(default=None, description="Filter by category"),
    db: DatabricksClient = Depends(get_databricks_client),
) -> AppCountsResponse:
    """Get counts of premium vs featured apps."""
    table = db.full_table_name

    where_clause = ""
    if category:
        where_clause = f"WHERE category = '{category}'"

    query = f"""
        SELECT
            COUNT(*) as total_apps,
            SUM(CASE WHEN is_premium = true THEN 1 ELSE 0 END) as premium_count,
            SUM(CASE WHEN is_featured = true THEN 1 ELSE 0 END) as featured_count,
            SUM(CASE WHEN is_premium = true AND is_featured = true THEN 1 ELSE 0 END) as premium_and_featured_count,
            SUM(CASE WHEN is_premium = true AND is_featured = false THEN 1 ELSE 0 END) as premium_only_count,
            SUM(CASE WHEN is_premium = false AND is_featured = true THEN 1 ELSE 0 END) as featured_only_count,
            SUM(CASE WHEN is_premium = false AND is_featured = false THEN 1 ELSE 0 END) as neither_count
        FROM {table}
        {where_clause}
    """
    results = db.execute_query(query)

    if not results:
        return AppCountsResponse(
            total_apps=0,
            premium_count=0,
            featured_count=0,
            premium_and_featured_count=0,
            premium_only_count=0,
            featured_only_count=0,
            neither_count=0,
        )

    return AppCountsResponse(**results[0])
