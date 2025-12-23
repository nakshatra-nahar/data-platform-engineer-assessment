# answers.md — Short Written Responses

## 1) APIs & Auth

### Endpoint Design: Daily Revenue API

**Path:** `GET /api/v1/analytics/revenue/daily`

**Query Parameters:**
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `start_date` | string (YYYY-MM-DD) | Yes | Start of date range (inclusive) |
| `end_date` | string (YYYY-MM-DD) | Yes | End of date range (inclusive) |
| `country` | string | No | ISO 3166-1 alpha-2 country code filter |
| `page` | integer | No | Page number (default: 1) |
| `page_size` | integer | No | Items per page (default: 50, max: 200) |

**JSON Response Shape:**
```json
{
  "data": [
    {
      "date": "2025-09-10",
      "country": "US",
      "total_revenue": 1250.50,
      "order_count": 15,
      "avg_order_value": 83.37
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 50,
    "total_items": 127,
    "total_pages": 3,
    "has_next": true,
    "has_previous": false
  },
  "meta": {
    "request_id": "req-abc123",
    "generated_at": "2025-09-15T10:30:00Z"
  }
}
```

**Pagination Strategy:** Offset-based pagination (simple, works well for relatively static analytics data). For very large datasets or real-time data, consider cursor-based pagination using `(date, country)` as the cursor.

### Authentication Model

- **OAuth2/OIDC with JWT:** Use OAuth2 authorization code flow for user-facing apps, client credentials for service-to-service
- **JWT tokens** containing: `sub` (user/service ID), `scope` (read:revenue, write:orders), `exp` (expiration)
- **API Gateway** validates JWT signature and scopes before routing to backend
- **Example:** `Authorization: Bearer <jwt_token>` with scope `analytics:read`

### Idempotency for Writes

Idempotency matters for:
- **Order creation endpoints:** Use `Idempotency-Key` header (UUID) to prevent duplicate orders on retries
- **Payment processing:** Store idempotency key with transaction; return cached result on retry
- **Implementation:** Hash `(idempotency_key, user_id)` → check Redis cache → return cached response or process new request

```
POST /api/v1/orders
Headers:
  Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000
  Authorization: Bearer <token>
```

---

## 2) Observability & Reliability

### Logs, Metrics, and Traces

**Logs (structured JSON):**
- Pipeline start/end with run_id, run_date, parameters
- Row counts at each stage (ingested, transformed, written)
- DQ check results (null counts, duplicate counts)
- Error details with stack traces on failure
- Example: `{"level":"INFO","run_id":"abc123","stage":"transform","rows_in":100,"rows_out":95}`

**Metrics (emit to Prometheus/CloudWatch):**
- `pipeline_duration_seconds` (histogram) — execution time distribution
- `pipeline_rows_processed_total` (counter) — cumulative rows processed
- `pipeline_dq_failures_total` (counter) — DQ issues by type (nulls, duplicates)
- `pipeline_runs_total` (counter) — by status (success, failure, retry)

**Traces (OpenTelemetry):**
- Span per pipeline stage: ingest_orders, ingest_events, transform, write
- Parent span for entire flow with `trace_id` propagated to downstream services
- Attributes: source file paths, row counts, duration per stage

### SLOs (Service Level Objectives)

| SLO | Target | Measurement | Why It Matters |
|-----|--------|-------------|----------------|
| **Pipeline Success Rate** | ≥ 99.5% over 7 days | `successful_runs / total_runs` | Ensures data freshness; downstream dashboards depend on daily updates |
| **Data Freshness** | ≤ 4 hours from source update | `current_time - max(loaded_at)` | Analysts need near-real-time data for operational decisions; >4h staleness triggers alert |

**Error Budget:** With 99.5% target, we allow ~2-3 failures per month before paging on-call.

### Runbook: Failed Pipeline Run

1. **Check Prefect/Airflow UI** for error message and failed task; identify if it's a transient error (network, API timeout) or data issue (schema change, corrupt file)

2. **Review logs** in CloudWatch/Loki for the specific `run_id`; look for DQ failures, type errors, or external service errors

3. **Retry vs Replay decision:**
   - **Retry:** If transient (network blip, temporary API unavailability) — use built-in retries or manual re-trigger
   - **Replay:** If data was partially written or source data changed — clear partial output, fix root cause, then re-run with same `run_date`

4. **Check data sources:** Verify source files exist and are accessible; check for schema drift in events.metadata_json

5. **Escalate if:** Multiple consecutive failures, data corruption detected, or >4 hour SLA breach imminent

**Note:** Idempotent writes (upsert on natural key) make replay safe without duplicates.

---

## 3) Scenario — CDC vs Batch (≤200 words)

**Choice: Batch** for orders ingestion in this scenario.

### Justification

**Cost:**
- Batch is significantly cheaper for low-to-medium volume (our ~100 orders/day)
- CDC requires always-on infrastructure (Debezium/Kafka) with higher base cost
- Batch runs once daily, paying only for compute during the ~5-minute window

**Operability & Failure Modes:**
- Batch is simpler to operate: single scheduled job, easy to re-run on failure
- CDC adds complexity: connector health monitoring, offset management, schema registry
- Batch failures are isolated to one run; CDC failures can cause cascading lag
- Full replay is trivial with batch (re-read source); CDC requires offset reset and careful handling

**Governance/PII:**
- Batch gives clear audit points: "Data as of 2025-09-15 02:00 UTC"
- PII handling is simpler with nightly jobs — can apply masking/encryption in one place
- CDC streams require real-time PII filtering, increasing compliance complexity

**When CDC makes sense:** High-volume (>10K events/hour), real-time requirements (<5 min latency), or event-sourced architectures. For daily analytics on order data, batch is the pragmatic choice.
