# src/pipeline.py
# Data Platform Assessment - Python Pipeline
# Implements: ingest → transform → write with schema drift handling and DQ checks

from pathlib import Path
from datetime import datetime
from collections import defaultdict
from typing import List, Dict, Any, Optional, Generator
import csv
import json
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).resolve().parents[1] / "sample_data"


# =============================================================================
# DATA INGESTION FUNCTIONS
# =============================================================================

def read_csv(path: Path) -> List[Dict[str, Any]]:
    """
    Return a list of dict rows from a CSV file.
    Handles empty files gracefully.
    """
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_ndjson(path: Path) -> Generator[Dict[str, Any], None, None]:
    """
    Yield JSON rows from an NDJSON file.
    Schema-drift tolerant: handles missing/extra fields gracefully.
    """
    with open(path, encoding="utf-8") as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as e:
                logger.warning(f"Skipping malformed JSON at line {line_num}: {e}")
                continue


def fetch_api_stub() -> List[Dict[str, Any]]:
    """
    Tiny API stub simulating an external API call.
    Returns additional customer metadata (e.g., segments).
    
    In production, this would be:
    - response = requests.get(API_ENDPOINT, headers=auth_headers)
    - return response.json()
    """
    # Simulated API response - customer segments
    return [
        {"customer_id": 101, "segment": "premium", "lifetime_value": 5000.0},
        {"customer_id": 102, "segment": "standard", "lifetime_value": 1200.0},
        {"customer_id": 103, "segment": "new", "lifetime_value": 300.0},
        {"customer_id": 104, "segment": "premium", "lifetime_value": 4500.0},
    ]


# =============================================================================
# DATA QUALITY CHECKS
# =============================================================================

class DataQualityError(Exception):
    """Custom exception for data quality failures."""
    pass


def check_nulls(rows: List[Dict], required_fields: List[str], source: str) -> Dict[str, int]:
    """
    Check for null/empty values in required fields.
    Returns dict of field -> null_count.
    Logs warnings but doesn't fail (soft check).
    """
    null_counts = defaultdict(int)
    for row in rows:
        for field in required_fields:
            value = row.get(field)
            if value is None or (isinstance(value, str) and value.strip() == ""):
                null_counts[field] += 1
    
    if null_counts:
        logger.warning(f"[DQ] Null values detected in {source}: {dict(null_counts)}")
    else:
        logger.info(f"[DQ] No null values in required fields for {source}")
    
    return dict(null_counts)


def check_duplicates(rows: List[Dict], key_field: str, source: str) -> List[Any]:
    """
    Check for duplicate values in a key field.
    Returns list of duplicate keys.
    """
    seen = set()
    duplicates = []
    for row in rows:
        key = row.get(key_field)
        if key in seen:
            duplicates.append(key)
        seen.add(key)
    
    if duplicates:
        logger.warning(f"[DQ] Duplicate {key_field} in {source}: {duplicates}")
    else:
        logger.info(f"[DQ] No duplicate {key_field} values in {source}")
    
    return duplicates


def validate_data_types(rows: List[Dict], type_checks: Dict[str, type], source: str) -> int:
    """
    Validate that fields can be coerced to expected types.
    Returns count of type errors.
    """
    error_count = 0
    for i, row in enumerate(rows):
        for field, expected_type in type_checks.items():
            value = row.get(field)
            if value is None:
                continue
            try:
                if expected_type == float:
                    float(value)
                elif expected_type == int:
                    int(value)
            except (ValueError, TypeError):
                error_count += 1
                if error_count <= 5:  # Limit log spam
                    logger.warning(f"[DQ] Type error in {source} row {i}: {field}={value}")
    
    if error_count == 0:
        logger.info(f"[DQ] All type validations passed for {source}")
    
    return error_count


# =============================================================================
# TRANSFORMATION FUNCTIONS
# =============================================================================

def safe_float(value: Any, default: float = 0.0) -> float:
    """Safely convert value to float, returning default on failure."""
    try:
        return float(value) if value is not None else default
    except (ValueError, TypeError):
        return default


def safe_int(value: Any, default: int = 0) -> int:
    """Safely convert value to int, returning default on failure."""
    try:
        return int(value) if value is not None else default
    except (ValueError, TypeError):
        return default


def parse_timestamp(ts_str: str) -> Optional[datetime]:
    """
    Parse ISO timestamp string to datetime.
    Schema-drift tolerant: handles multiple formats.
    """
    if not ts_str:
        return None
    
    formats = [
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
    ]
    
    for fmt in formats:
        try:
            return datetime.strptime(ts_str, fmt)
        except ValueError:
            continue
    
    logger.warning(f"Could not parse timestamp: {ts_str}")
    return None


def extract_date(ts_str: str) -> str:
    """Extract YYYY-MM-DD from timestamp string."""
    dt = parse_timestamp(ts_str)
    return dt.strftime("%Y-%m-%d") if dt else "unknown"


def get_nested_value(data: Dict, key: str, default: Any = None) -> Any:
    """
    Safely get nested value from dict.
    Schema-drift tolerant: returns default if key missing.
    """
    return data.get(key, default)


# =============================================================================
# MAIN PIPELINE
# =============================================================================

def build_curated_output() -> List[Dict[str, Any]]:
    """
    Ingest sample files and produce a curated view.
    
    Steps:
    1. Load orders, order_items, customers, events, and API stub data
    2. Run DQ checks on all sources
    3. Join/aggregate to produce daily metrics per customer
    4. Return list[dict] with: customer_id, day, country, revenue, event_count, segment
    """
    logger.info("=" * 60)
    logger.info("Starting pipeline: build_curated_output")
    logger.info("=" * 60)
    
    # -------------------------------------------------------------------------
    # Step 1: Ingest data from all sources
    # -------------------------------------------------------------------------
    logger.info("Step 1: Ingesting data sources...")
    
    orders = read_csv(DATA_DIR / "orders.csv")
    logger.info(f"  Loaded {len(orders)} orders")
    
    order_items = read_csv(DATA_DIR / "order_items.csv")
    logger.info(f"  Loaded {len(order_items)} order items")
    
    customers = read_csv(DATA_DIR / "customers.csv")
    logger.info(f"  Loaded {len(customers)} customers")
    
    events = list(read_ndjson(DATA_DIR / "events.ndjson"))
    logger.info(f"  Loaded {len(events)} events")
    
    api_data = fetch_api_stub()
    logger.info(f"  Loaded {len(api_data)} API records (customer segments)")
    
    # -------------------------------------------------------------------------
    # Step 2: Data Quality Checks
    # -------------------------------------------------------------------------
    logger.info("Step 2: Running data quality checks...")
    
    dq_results = {
        "orders_nulls": check_nulls(orders, ["order_id", "customer_id", "order_ts"], "orders"),
        "orders_duplicates": check_duplicates(orders, "order_id", "orders"),
        "customers_nulls": check_nulls(customers, ["customer_id", "email"], "customers"),
        "customers_duplicates": check_duplicates(customers, "customer_id", "customers"),
        "events_duplicates": check_duplicates(events, "event_id", "events"),
    }
    
    # Validate numeric types
    validate_data_types(orders, {"total_amount": float, "order_id": int}, "orders")
    validate_data_types(order_items, {"qty": int, "unit_price": float}, "order_items")
    
    # -------------------------------------------------------------------------
    # Step 3: Build lookup dictionaries for joins
    # -------------------------------------------------------------------------
    logger.info("Step 3: Building lookup structures...")
    
    # Customer lookup: customer_id -> {country, email, ...}
    customer_lookup = {
        safe_int(c["customer_id"]): {
            "country": c.get("country", "unknown"),
            "email": c.get("email", ""),
            "created_ts": c.get("created_ts", ""),
        }
        for c in customers
    }
    
    # API segment lookup: customer_id -> segment info
    segment_lookup = {
        safe_int(a["customer_id"]): {
            "segment": a.get("segment", "unknown"),
            "lifetime_value": safe_float(a.get("lifetime_value", 0)),
        }
        for a in api_data
    }
    
    # -------------------------------------------------------------------------
    # Step 4: Aggregate metrics by customer and day
    # -------------------------------------------------------------------------
    logger.info("Step 4: Aggregating daily metrics per customer...")
    
    # Structure: {(customer_id, day): {"revenue": X, "order_count": Y, ...}}
    daily_metrics = defaultdict(lambda: {
        "revenue": 0.0,
        "order_count": 0,
        "event_count": 0,
        "order_ids": set(),
    })
    
    # Process orders (only 'paid' orders contribute to revenue)
    for order in orders:
        customer_id = safe_int(order.get("customer_id"))
        day = extract_date(order.get("order_ts", ""))
        status = order.get("status", "")
        
        key = (customer_id, day)
        daily_metrics[key]["order_count"] += 1
        daily_metrics[key]["order_ids"].add(order.get("order_id"))
        
        if status == "paid":
            daily_metrics[key]["revenue"] += safe_float(order.get("total_amount"))
    
    # Process events (count by customer/day)
    for event in events:
        customer_id = safe_int(event.get("customer_id"))
        day = extract_date(event.get("ts", ""))
        
        key = (customer_id, day)
        daily_metrics[key]["event_count"] += 1
        
        # Schema-drift tolerant: safely handle metadata_json
        # Even if new fields appear, we don't break
        metadata = event.get("metadata_json", {})
        if isinstance(metadata, str):
            try:
                metadata = json.loads(metadata)
            except json.JSONDecodeError:
                metadata = {}
        # We can extract specific fields if needed, but don't require them
        _ = get_nested_value(metadata, "path")  # Example: won't fail if missing
    
    # -------------------------------------------------------------------------
    # Step 5: Build final curated output
    # -------------------------------------------------------------------------
    logger.info("Step 5: Building curated output...")
    
    curated_rows = []
    for (customer_id, day), metrics in sorted(daily_metrics.items()):
        customer_info = customer_lookup.get(customer_id, {})
        segment_info = segment_lookup.get(customer_id, {})
        
        row = {
            "customer_id": customer_id,
            "day": day,
            "country": customer_info.get("country", "unknown"),
            "segment": segment_info.get("segment", "unknown"),
            "revenue": round(metrics["revenue"], 2),
            "order_count": metrics["order_count"],
            "event_count": metrics["event_count"],
        }
        curated_rows.append(row)
    
    logger.info(f"Pipeline complete: Generated {len(curated_rows)} curated rows")
    logger.info("=" * 60)
    
    return curated_rows


def write_curated_csv(rows: List[Dict], path: Path) -> int:
    """Write curated rows to a CSV file."""
    if not rows:
        logger.warning("No rows to write")
        return 0
    
    fieldnames = list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    
    logger.info(f"Wrote {len(rows)} rows to {path}")
    return len(rows)


# =============================================================================
# ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    out_rows = build_curated_output()
    out_path = Path("curated_daily_customer_metrics.csv")
    n = write_curated_csv(out_rows, out_path)
    print(f"\n✓ Wrote {n} rows to {out_path.resolve()}")
