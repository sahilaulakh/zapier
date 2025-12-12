
---

## Data Modeling: Medallion Architecture

This project uses the **Medallion Architecture** (Bronze → Silver → Gold) for data modeling in Databricks. This layered approach provides data quality, lineage tracking, and separation of concerns.

### Create Catalog and Schema

```sql
-- Use the catalog
USE CATALOG interview_data_pde;

-- Use the schema
USE SCHEMA sahilaulakh023_gmailcom;
```

### Bronze Layer: Raw Data

The bronze layer contains raw, unprocessed data as ingested from source systems. No transformations are applied.

```sql
-- Create Bronze Table
-- FOR CREATING BRONZE TABLE
CREATE OR REPLACE TABLE raw_apps_bronze AS

SELECT *, '20251022' AS app_date_raw
FROM read_files('dbfs:/Volumes/interview_data_pde/app_insights_assignment/raw_apps/20251022/apps.json', format => 'json')

UNION ALL
SELECT *, '20251023'
FROM read_files('dbfs:/Volumes/interview_data_pde/app_insights_assignment/raw_apps/20251023/apps.json', format => 'json')

UNION ALL
SELECT *, '20251024'
FROM read_files('dbfs:/Volumes/interview_data_pde/app_insights_assignment/raw_apps/20251024/apps.json', format => 'json')

UNION ALL
SELECT *, '20251025'
FROM read_files('dbfs:/Volumes/interview_data_pde/app_insights_assignment/raw_apps/20251025/apps.json', format => 'json')

UNION ALL
SELECT *, '20251026'
FROM read_files('dbfs:/Volumes/interview_data_pde/app_insights_assignment/raw_apps/20251026/apps.json', format => 'json')

UNION ALL
SELECT *, '20251027'
FROM read_files('dbfs:/Volumes/interview_data_pde/app_insights_assignment/raw_apps/20251027/apps.json', format => 'json')

UNION ALL
SELECT *, '20251028'
FROM read_files('dbfs:/Volumes/interview_data_pde/app_insights_assignment/raw_apps/20251028/apps.json', format => 'json');

-- Sample Query: View raw data
SELECT * FROM app_insights_raw_bronze LIMIT 10;
```

### Silver Layer: Cleansed Data

The silver layer contains cleaned, validated, and typed data. Data quality rules are applied here.

```sql
-- Create Silver Table
CREATE OR REPLACE TABLE apps_silver AS
SELECT
    -- Identifiers
    id AS app_id,
    canonical_id,
    internal_id,
    slug,

    -- Basic Metadata
    name,
    description,
    external_url,
    api_docs_url,
    learn_more_url,
    app_profile_url,
    invite_url,

    -- Dates
    app_date,
    ingestion_ts,
    age_in_days,
    days_since_last_update,

    -- Engagement
    zap_usage_count,
    popularity,
    request_count,

    -- Flags
    is_featured,
    is_premium,
    is_beta,
    is_public,
    is_built_in,
    is_upcoming,

    -- Category Flattening (safe)
    get(categories, 0).id       AS primary_category_id,
    get(categories, 0).title    AS primary_category_title,
    get(categories, 0).slug     AS primary_category_slug,
    get(categories, 0).type_of  AS primary_category_type,

    -- Images (flatten struct)
    images.url_16x16    AS image_16,
    images.url_32x32    AS image_32,
    images.url_64x64    AS image_64,
    images.url_128x128  AS image_128,

    -- Display features
    banner,
    primary_color,
    hashtag

FROM raw_apps_bronze;

-- Sample Query: Find duplicates
SELECT app_id, app_date, COUNT(*) as cnt
FROM app_insights_silver
GROUP BY app_id, app_date
HAVING COUNT(*) > 1;
```

### Gold Layer: Business-Ready Data

The gold layer contains aggregated, business-ready data optimized for analytics and API consumption.

```sql
-- Create Gold Table
CREATE OR REPLACE TABLE app_insights_daily_gold
USING DELTA
PARTITIONED BY (app_date) AS
SELECT
    app_date,
    app_id,
    name,
    primary_category_title AS category,
    is_featured,
    is_premium,
    zap_usage_count,
    popularity,
    request_count,
    days_since_last_update,
    ingestion_ts
FROM apps_silver;

-- Sample Query: Top apps by usage
SELECT app_id, name, category, zap_usage_count
FROM app_insights_daily_gold
ORDER BY zap_usage_count DESC
LIMIT 10;

-- Sample Query: Recently updated apps
SELECT app_id, name, days_since_last_update
FROM app_insights_daily_gold
WHERE days_since_last_update <= 7
ORDER BY days_since_last_update ASC;

-- Sample Query: Premium vs Featured breakdown
SELECT
    COUNT(*) as total_apps,
    SUM(CASE WHEN is_premium THEN 1 ELSE 0 END) as premium_count,
    SUM(CASE WHEN is_featured THEN 1 ELSE 0 END) as featured_count,
    SUM(CASE WHEN is_premium AND is_featured THEN 1 ELSE 0 END) as both_count
FROM app_insights_daily_gold;

-- Sample Query: Category distribution
SELECT
    category,
    COUNT(*) as app_count,
    SUM(zap_usage_count) as total_usage,
    AVG(populartity) as avg_popularity
FROM app_insights_daily_gold
GROUP BY category
ORDER BY total_usage DESC;
```

---

## Architecture, Assumptions & Tradeoffs

### Architectural Reasoning

#### 1. Medallion Architecture Choice
- **Why**: Provides clear separation between raw ingestion, data cleaning, and business logic
- **Bronze**: Preserves raw data for debugging, reprocessing, and audit trails
- **Silver**: Centralized location for data quality rules and type enforcement
- **Gold**: Optimized for query performance with pre-aggregated, deduplicated data

#### 2. Delta Lake Format
- **Why**: ACID transactions, time travel, schema evolution, and efficient upserts
- **Benefit**: Can reprocess historical data if business logic changes
- **Tradeoff**: Slightly higher storage cost compared to Parquet alone

#### 3. FastAPI for API Layer
- **Why**: High performance async framework with automatic OpenAPI documentation
- **Benefit**: Type hints with Pydantic provide runtime validation and clear contracts
- **Tradeoff**: Python GIL limits true parallelism; for extreme scale, consider Go/Rust

#### 4. Direct Databricks SQL Connector
- **Why**: Official connector optimized for Databricks SQL Warehouses
- **Benefit**: Leverages serverless SQL compute, automatic scaling
- **Tradeoff**: Connection latency (~100-500ms cold start); mitigated by connection pooling

### Assumptions

1. **Data Volume**: Assumes moderate data volume (millions of rows). For billions of rows, consider:
   - Pre-aggregated summary tables
   - Materialized views

2. **Update Frequency**: Assumes daily batch updates. For real-time:
   - Use Delta Live Tables with streaming
   - Implement change data capture (CDC)

3. **Single Region**: Assumes single Databricks workspace. For multi-region:
   - Consider Unity Catalog cross-region replication
   - Regional API deployments with data locality

4. **Authentication**: Assumes Personal Access Token (PAT) for simplicity. Production should use:
   - Service Principal with OAuth
   - Managed Identity (Azure) or IAM roles (AWS)

5. **Data Schema**: Assumes schema is stable. The `populartity` typo is preserved to match source data.

### Tradeoffs

| Decision | Benefit | Tradeoff |
|----------|---------|----------|
| **All columns as STRING in Bronze** | Handles dirty data without failures | Requires explicit casting in Silver layer |
| **Separate Bronze/Silver/Gold tables** | Clear lineage, reprocessing capability | 3x storage cost, ETL complexity |
| **Synchronous API queries** | Simple implementation | Higher latency for complex queries; consider async or pre-computed |
| **No caching in initial implementation** | Fresh data on every request | Higher load on Databricks; add Redis for production |
| **String interpolation in SQL** | Simple dynamic queries | SQL injection risk; use parameterized queries in production |
| **Single Gold table** | Simple querying | May need separate aggregation tables for different time granularities |
| **Config file for catalog/schema** | Flexible deployment | Requires config management; consider environment variables only |

### Future Improvements

1. **Incremental Processing**: Use Delta Lake merge operations instead of full table rewrites
2. **Data Quality Framework**: Implement Great Expectations or Delta Live Tables expectations
3. **Partitioning Strategy**: Partition gold table by `app_date` for time-based queries
4. **Materialized Views**: Pre-compute common aggregations for faster API response
5. **Query Caching**: Redis/Memcached layer between API and Databricks
6. **Observability**: OpenTelemetry tracing from API through to Databricks queries

---

Analytics API built by using FAST API

## Project Structure

```
final/
├── app/
│   ├── __init__.py
│   ├── config.py      # Configuration loading from YAML + environment variables
│   ├── database.py    # Databricks SQL connector client
│   ├── models.py      # Pydantic response models
│   ├── routes.py      # API endpoint definitions
│   └── main.py        # FastAPI application entry point
├── config/
│   ├── settings.yaml  # Application configuration
│   └── .env.example   # Example environment variables
├── requirements.txt
└── README.md
```

## Setup

### 1. Create Virtual Environment

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Copy the example environment file and fill in your Databricks credentials:

```bash
cp config/.env.example config/.env
```

Edit `config/.env` with your values:

```
DATABRICKS_HOST=your-workspace.cloud.databricks.com
DATABRICKS_HTTP_PATH=/sql/1.0/warehouses/your-warehouse-id
DATABRICKS_TOKEN=your-personal-access-token
```

### 4. Update Configuration

Edit `config/settings.yaml` to set your catalog and schema:

```yaml
databricks:
  host: "${DATABRICKS_HOST}"
  http_path: "${DATABRICKS_HTTP_PATH}"
  token: "${DATABRICKS_TOKEN}"
  catalog: "your_catalog"
  schema: "your_schema"
  table: "app_insights_daily_gold"
```

### 5. Run the Application

```bash
python -m app.main
```

Or with uvicorn directly:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## API Endpoints

### Health Check
```bash
curl http://localhost:8000/health
```

### Top Apps by Usage
Returns apps ranked by `zap_usage_count` (descending).

```bash
# Default (10 results)
curl "http://localhost:8000/api/v1/apps/top-by-usage"

# With pagination and category filter
curl "http://localhost:8000/api/v1/apps/top-by-usage?limit=5&offset=0&category=Productivity"
```

### Recently Updated Apps
Returns apps sorted by `days_since_last_update` (ascending).

```bash
# Default (10 results)
curl "http://localhost:8000/api/v1/apps/recently-updated"

# Filter by max days since update
curl "http://localhost:8000/api/v1/apps/recently-updated?limit=10&max_days=30"
```

### Premium vs Featured App Counts
Returns breakdown of premium and featured app counts.

```bash
# All apps
curl "http://localhost:8000/api/v1/apps/counts"

# Filter by category
curl "http://localhost:8000/api/v1/apps/counts?category=Productivity"
```

### API Documentation
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Data Schema

The API queries the `app_insights_daily_gold` table with the following columns:

| Column | Type | Description |
|--------|------|-------------|
| app_date | date | Date of the record |
| app_id | string | Unique app identifier |
| name | string | App name |
| category | string | App category |
| is_featured | boolean | Whether the app is featured |
| is_premium | boolean | Whether the app is premium |
| zap_usage_count | int | Number of zap usages |
| popularity | int | Popularity score |
| request_count | int | Number of requests |
| days_since_last_update | int | Days since last update |
| ingestion_ts | timestamp | Ingestion timestamp |

---

## Production Readiness Steps

### 1. Security Enhancements

#### Use Secret Management
Replace `.env` files with a proper secret manager:

```python
# Example: AWS Secrets Manager
import boto3
from botocore.exceptions import ClientError

def get_secret(secret_name: str) -> dict:
    client = boto3.client("secretsmanager")
    response = client.get_secret_value(SecretId=secret_name)
    return json.loads(response["SecretString"])
```

#### Add Authentication
Implement API authentication using OAuth2 or API keys:

```python
from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader

api_key_header = APIKeyHeader(name="X-API-Key")

async def verify_api_key(api_key: str = Security(api_key_header)):
    if api_key != settings.api_key:
        raise HTTPException(status_code=403, detail="Invalid API Key")
    return api_key

# Apply to routes
@router.get("/top-by-usage", dependencies=[Depends(verify_api_key)])
```

#### SQL Injection Prevention
Use parameterized queries instead of string formatting:

```python
# Current (vulnerable)
where_clause = f"WHERE category = '{category}'"

# Production-ready (safe)
query = "SELECT * FROM table WHERE category = :category"
cursor.execute(query, {"category": category})
```

### 2. Connection Pooling

Implement connection pooling for better performance:

```python
from databricks.sql import connect
from contextlib import contextmanager

class DatabricksPool:
    def __init__(self, pool_size: int = 5):
        self._pool = queue.Queue(maxsize=pool_size)
        for _ in range(pool_size):
            self._pool.put(self._create_connection())

    @contextmanager
    def get_connection(self):
        conn = self._pool.get()
        try:
            yield conn
        finally:
            self._pool.put(conn)
```

### 3. Caching

Add Redis caching for frequently accessed data:

```python
import redis
from functools import wraps

redis_client = redis.Redis(host="localhost", port=6379, db=0)

def cache(ttl_seconds: int = 300):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            cache_key = f"{func.__name__}:{hash(str(args) + str(kwargs))}"
            cached = redis_client.get(cache_key)
            if cached:
                return json.loads(cached)
            result = func(*args, **kwargs)
            redis_client.setex(cache_key, ttl_seconds, json.dumps(result))
            return result
        return wrapper
    return decorator
```

### 4. Logging and Monitoring

Add structured logging:

```python
import logging
import structlog

structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer()
    ]
)

logger = structlog.get_logger()

# Usage
logger.info("query_executed", table=table, duration_ms=elapsed)
```

Add metrics with Prometheus:

```python
from prometheus_fastapi_instrumentator import Instrumentator

Instrumentator().instrument(app).expose(app)
```

### 5. Error Handling

Add global exception handling:

```python
from fastapi import Request
from fastapi.responses import JSONResponse

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("unhandled_exception", error=str(exc), path=request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )

@app.exception_handler(DatabricksError)
async def databricks_exception_handler(request: Request, exc: DatabricksError):
    logger.error("databricks_error", error=str(exc))
    return JSONResponse(
        status_code=503,
        content={"detail": "Database temporarily unavailable"}
    )
```

### 6. Rate Limiting

Add rate limiting to protect the API:

```python
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter

@router.get("/top-by-usage")
@limiter.limit("100/minute")
async def get_top_apps_by_usage(request: Request, ...):
    ...
```

### 7. Health Checks

Enhance health checks to verify dependencies:

```python
@app.get("/health")
async def health_check():
    return {"status": "healthy"}

@app.get("/health/ready")
async def readiness_check(db: DatabricksClient = Depends(get_databricks_client)):
    try:
        db.execute_query("SELECT 1")
        return {"status": "ready", "database": "connected"}
    except Exception as e:
        return JSONResponse(
            status_code=503,
            content={"status": "not ready", "database": "disconnected"}
        )
```

### 8. Containerization

Create a `Dockerfile`:

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Create `docker-compose.yml`:

```yaml
version: "3.8"
services:
  api:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DATABRICKS_HOST=${DATABRICKS_HOST}
      - DATABRICKS_HTTP_PATH=${DATABRICKS_HTTP_PATH}
      - DATABRICKS_TOKEN=${DATABRICKS_TOKEN}
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
```

### 9. CI/CD Pipeline

Example GitHub Actions workflow (`.github/workflows/ci.yml`):

```yaml
name: CI/CD

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: pip install -r requirements.txt
      - run: pip install pytest pytest-cov
      - run: pytest --cov=app tests/

  deploy:
    needs: test
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    steps:
      - uses: actions/checkout@v4
      - name: Build and push Docker image
        run: |
          docker build -t apps-api:${{ github.sha }} .
          # Push to your container registry
```

### 10. Testing

Add comprehensive tests:

```python
# tests/test_routes.py
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from app.main import app

client = TestClient(app)

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}

@patch("app.routes.get_databricks_client")
def test_top_apps_by_usage(mock_db):
    mock_client = MagicMock()
    mock_client.execute_query.return_value = [
        {"app_id": "1", "name": "Test App", "category": "Productivity",
         "zap_usage_count": 100, "popularity": 50, "is_premium": True, "is_featured": False}
    ]
    mock_client.full_table_name = "catalog.schema.table"
    mock_db.return_value = mock_client

    response = client.get("/api/v1/apps/top-by-usage")
    assert response.status_code == 200
```

Run tests:

```bash
pip install pytest pytest-cov
pytest --cov=app tests/
```

## Production Deployment Checklist

- [ ] Replace `.env` with secret manager
- [ ] Implement API authentication
- [ ] Use parameterized SQL queries
- [ ] Add connection pooling
- [ ] Implement caching layer (Redis)
- [ ] Set up structured logging
- [ ] Add Prometheus metrics
- [ ] Implement rate limiting
- [ ] Create Docker container
- [ ] Set up CI/CD pipeline
- [ ] Write unit and integration tests
- [ ] Configure health/readiness probes
- [ ] Set up alerting and monitoring
- [ ] Document API with OpenAPI spec
- [ ] Implement request tracing (OpenTelemetry)
