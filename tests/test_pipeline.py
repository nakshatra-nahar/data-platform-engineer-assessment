# tests/test_pipeline.py
# Unit tests for the data pipeline
# Tests cover: DQ checks, transformations, and curated output

import pytest
import tempfile
import json
from pathlib import Path

from src.pipeline import (
    build_curated_output,
    check_nulls,
    check_duplicates,
    validate_data_types,
    safe_float,
    safe_int,
    parse_timestamp,
    extract_date,
    get_nested_value,
    read_csv,
    read_ndjson,
)


# =============================================================================
# Tests for Data Quality Functions
# =============================================================================

class TestCheckNulls:
    """Tests for the check_nulls DQ function."""
    
    def test_no_nulls(self):
        """Should return empty dict when no nulls present."""
        rows = [
            {"id": 1, "name": "Alice", "value": 100},
            {"id": 2, "name": "Bob", "value": 200},
        ]
        result = check_nulls(rows, ["id", "name"], "test")
        assert result == {}
    
    def test_detects_none_values(self):
        """Should detect None values in required fields."""
        rows = [
            {"id": 1, "name": "Alice"},
            {"id": None, "name": "Bob"},
            {"id": 3, "name": None},
        ]
        result = check_nulls(rows, ["id", "name"], "test")
        assert result == {"id": 1, "name": 1}
    
    def test_detects_empty_strings(self):
        """Should detect empty string values as nulls."""
        rows = [
            {"id": 1, "name": ""},
            {"id": 2, "name": "  "},  # whitespace only
        ]
        result = check_nulls(rows, ["name"], "test")
        assert result == {"name": 2}
    
    def test_missing_fields_counted_as_null(self):
        """Should count missing fields as nulls."""
        rows = [
            {"id": 1},  # missing 'name'
            {"id": 2, "name": "Bob"},
        ]
        result = check_nulls(rows, ["id", "name"], "test")
        assert result == {"name": 1}


class TestCheckDuplicates:
    """Tests for the check_duplicates DQ function."""
    
    def test_no_duplicates(self):
        """Should return empty list when no duplicates."""
        rows = [
            {"id": 1, "name": "Alice"},
            {"id": 2, "name": "Bob"},
        ]
        result = check_duplicates(rows, "id", "test")
        assert result == []
    
    def test_detects_duplicates(self):
        """Should detect and return duplicate key values."""
        rows = [
            {"id": 1, "name": "Alice"},
            {"id": 2, "name": "Bob"},
            {"id": 1, "name": "Carol"},  # duplicate id
        ]
        result = check_duplicates(rows, "id", "test")
        assert result == [1]
    
    def test_multiple_duplicates(self):
        """Should detect multiple duplicate occurrences."""
        rows = [
            {"id": 1}, {"id": 1}, {"id": 1},  # 3 occurrences
            {"id": 2}, {"id": 2},  # 2 occurrences
        ]
        result = check_duplicates(rows, "id", "test")
        assert result == [1, 1, 2]  # 2 extra 1s, 1 extra 2


class TestValidateDataTypes:
    """Tests for the validate_data_types DQ function."""
    
    def test_valid_types(self):
        """Should return 0 errors for valid types."""
        rows = [
            {"amount": "100.50", "qty": "5"},
            {"amount": "200", "qty": "10"},
        ]
        result = validate_data_types(rows, {"amount": float, "qty": int}, "test")
        assert result == 0
    
    def test_invalid_float(self):
        """Should count invalid float conversions."""
        rows = [
            {"amount": "not_a_number"},
            {"amount": "100.50"},
        ]
        result = validate_data_types(rows, {"amount": float}, "test")
        assert result == 1
    
    def test_skips_none_values(self):
        """Should skip None values without counting as errors."""
        rows = [
            {"amount": None},
            {"amount": "100.50"},
        ]
        result = validate_data_types(rows, {"amount": float}, "test")
        assert result == 0


# =============================================================================
# Tests for Transformation Functions
# =============================================================================

class TestSafeFloat:
    """Tests for the safe_float conversion function."""
    
    def test_valid_float_string(self):
        assert safe_float("123.45") == 123.45
    
    def test_valid_int_string(self):
        assert safe_float("100") == 100.0
    
    def test_actual_float(self):
        assert safe_float(99.99) == 99.99
    
    def test_none_returns_default(self):
        assert safe_float(None) == 0.0
        assert safe_float(None, default=999.0) == 999.0
    
    def test_invalid_returns_default(self):
        assert safe_float("not_a_number") == 0.0
        assert safe_float("abc", default=-1.0) == -1.0


class TestSafeInt:
    """Tests for the safe_int conversion function."""
    
    def test_valid_int_string(self):
        assert safe_int("42") == 42
    
    def test_actual_int(self):
        assert safe_int(100) == 100
    
    def test_none_returns_default(self):
        assert safe_int(None) == 0
        assert safe_int(None, default=-1) == -1
    
    def test_invalid_returns_default(self):
        assert safe_int("not_an_int") == 0
    
    def test_float_string_returns_default(self):
        # "123.45" cannot be directly converted to int
        assert safe_int("123.45") == 0


class TestParseTimestamp:
    """Tests for the parse_timestamp function."""
    
    def test_iso_with_z(self):
        result = parse_timestamp("2025-09-10T09:05:00Z")
        assert result is not None
        assert result.year == 2025
        assert result.month == 9
        assert result.day == 10
    
    def test_iso_without_z(self):
        result = parse_timestamp("2025-09-10T09:05:00")
        assert result is not None
        assert result.hour == 9
    
    def test_date_only(self):
        result = parse_timestamp("2025-09-10")
        assert result is not None
        assert result.day == 10
    
    def test_empty_string_returns_none(self):
        assert parse_timestamp("") is None
    
    def test_invalid_format_returns_none(self):
        assert parse_timestamp("not-a-date") is None


class TestExtractDate:
    """Tests for the extract_date function."""
    
    def test_extracts_date_from_timestamp(self):
        assert extract_date("2025-09-10T09:05:00Z") == "2025-09-10"
    
    def test_handles_date_only(self):
        assert extract_date("2025-09-10") == "2025-09-10"
    
    def test_invalid_returns_unknown(self):
        assert extract_date("invalid") == "unknown"


class TestGetNestedValue:
    """Tests for the get_nested_value helper."""
    
    def test_existing_key(self):
        data = {"path": "/home", "user": "alice"}
        assert get_nested_value(data, "path") == "/home"
    
    def test_missing_key_returns_default(self):
        data = {"path": "/home"}
        assert get_nested_value(data, "missing") is None
        assert get_nested_value(data, "missing", default="N/A") == "N/A"


# =============================================================================
# Tests for File I/O Functions
# =============================================================================

class TestReadCsv:
    """Tests for the read_csv function."""
    
    def test_reads_csv_to_dict_list(self, tmp_path):
        csv_file = tmp_path / "test.csv"
        csv_file.write_text("id,name,value\n1,Alice,100\n2,Bob,200\n")
        
        result = read_csv(csv_file)
        
        assert len(result) == 2
        assert result[0] == {"id": "1", "name": "Alice", "value": "100"}
        assert result[1] == {"id": "2", "name": "Bob", "value": "200"}
    
    def test_empty_file_returns_empty_list(self, tmp_path):
        csv_file = tmp_path / "empty.csv"
        csv_file.write_text("")
        
        result = read_csv(csv_file)
        assert result == []


class TestReadNdjson:
    """Tests for the read_ndjson function."""
    
    def test_reads_ndjson_lines(self, tmp_path):
        ndjson_file = tmp_path / "test.ndjson"
        ndjson_file.write_text(
            '{"id": 1, "name": "Alice"}\n'
            '{"id": 2, "name": "Bob"}\n'
        )
        
        result = list(read_ndjson(ndjson_file))
        
        assert len(result) == 2
        assert result[0] == {"id": 1, "name": "Alice"}
        assert result[1] == {"id": 2, "name": "Bob"}
    
    def test_skips_empty_lines(self, tmp_path):
        ndjson_file = tmp_path / "test.ndjson"
        ndjson_file.write_text(
            '{"id": 1}\n'
            '\n'
            '{"id": 2}\n'
        )
        
        result = list(read_ndjson(ndjson_file))
        assert len(result) == 2
    
    def test_handles_malformed_json(self, tmp_path):
        """Should skip malformed JSON lines and continue."""
        ndjson_file = tmp_path / "test.ndjson"
        ndjson_file.write_text(
            '{"id": 1}\n'
            'not valid json\n'
            '{"id": 2}\n'
        )
        
        result = list(read_ndjson(ndjson_file))
        assert len(result) == 2  # Skipped the bad line


# =============================================================================
# Integration Test for build_curated_output
# =============================================================================

class TestBuildCuratedOutput:
    """Integration tests for the main pipeline function."""
    
    def test_returns_non_empty_list(self):
        """The function should return a non-empty list of dicts."""
        rows = build_curated_output()
        
        assert isinstance(rows, list)
        assert len(rows) > 0
    
    def test_output_has_required_fields(self):
        """Each row should have the expected fields."""
        rows = build_curated_output()
        
        required_fields = {"customer_id", "day", "country", "revenue", "event_count"}
        for row in rows:
            assert required_fields.issubset(set(row.keys())), f"Missing fields in: {row}"
    
    def test_revenue_is_numeric(self):
        """Revenue should be a numeric value."""
        rows = build_curated_output()
        
        for row in rows:
            assert isinstance(row["revenue"], (int, float))
    
    def test_customer_ids_are_integers(self):
        """Customer IDs should be integers."""
        rows = build_curated_output()
        
        for row in rows:
            assert isinstance(row["customer_id"], int)
    
    def test_no_unknown_dates(self):
        """All dates should be parsed successfully (not 'unknown')."""
        rows = build_curated_output()
        
        # With valid sample data, we shouldn't have 'unknown' dates
        unknown_dates = [r for r in rows if r["day"] == "unknown"]
        assert len(unknown_dates) == 0, f"Found rows with unknown dates: {unknown_dates}"


# =============================================================================
# Schema Drift Tolerance Tests
# =============================================================================

class TestSchemaDriftTolerance:
    """Tests to verify schema drift doesn't break the pipeline."""
    
    def test_extra_fields_in_events_metadata(self, tmp_path, monkeypatch):
        """Adding new fields to events.metadata_json shouldn't break parsing."""
        # This test verifies that get_nested_value handles missing keys gracefully
        event_with_extra_fields = {
            "event_id": "e1",
            "customer_id": 101,
            "ts": "2025-09-10T09:00:00Z",
            "event_type": "pageview",
            "metadata_json": {
                "path": "/home",
                "new_field": "extra_data",  # New field added
                "another_new_field": {"nested": "data"},
            }
        }
        
        # Verify we can safely access expected and unexpected fields
        metadata = event_with_extra_fields["metadata_json"]
        assert get_nested_value(metadata, "path") == "/home"
        assert get_nested_value(metadata, "new_field") == "extra_data"
        assert get_nested_value(metadata, "missing_field") is None  # Doesn't crash
