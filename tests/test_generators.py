"""Tests for data generators."""

import pytest
import numpy as np
from datetime import datetime, date
from decimal import Decimal

from mockmyschema.generators.primitives import PrimitiveGenerator
from mockmyschema.generators.semantic import SemanticGenerator
from mockmyschema.generators.temporal import TemporalGenerator
from mockmyschema.generators.reference import ReferenceGenerator
from mockmyschema.generators.distribution import DistributionGenerator
from mockmyschema.schema.models import ColumnDef


class TestDistributionGenerator:
    """Test suite for DistributionGenerator."""
    
    def test_uniform_distribution(self):
        """Test uniform distribution generation."""
        gen = DistributionGenerator(seed=42)
        values = gen.uniform(1000, min_val=0, max_val=100)
        
        assert len(values) == 1000
        assert np.all(values >= 0)
        assert np.all(values <= 100)
        assert 40 < np.mean(values) < 60  # Should be around 50
    
    def test_normal_distribution(self):
        """Test normal distribution generation."""
        gen = DistributionGenerator(seed=42)
        values = gen.normal(1000, mean=50, std=10)
        
        assert len(values) == 1000
        assert 40 < np.mean(values) < 60  # Should be around mean
        assert 8 < np.std(values) < 12   # Should be around std
    
    def test_zipf_distribution(self):
        """Test Zipf distribution generation."""
        gen = DistributionGenerator(seed=42)
        values = gen.zipf(1000, a=2.0)
        
        assert len(values) == 1000
        assert np.all(values > 0)
        # Zipf should have many small values, few large ones
        assert np.sum(values == 1) > np.sum(values == 10)
    
    def test_weighted_choice(self):
        """Test weighted random choice."""
        gen = DistributionGenerator(seed=42)
        values = ["A", "B", "C"]
        weights = [70, 20, 10]  # A should appear most often
        
        result = gen.weighted_choice(1000, values, weights)
        
        assert len(result) == 1000
        a_count = np.sum(result == "A")
        b_count = np.sum(result == "B")
        c_count = np.sum(result == "C")
        
        # A should appear most often
        assert a_count > b_count > c_count


class TestPrimitiveGenerator:
    """Test suite for PrimitiveGenerator."""
    
    def test_generate_sequence(self):
        """Test sequence generation."""
        gen = PrimitiveGenerator(seed=42)
        values = gen.generate_sequence(10, start=5, step=2)
        
        expected = [5, 7, 9, 11, 13, 15, 17, 19, 21, 23]
        assert list(values) == expected
    
    def test_generate_uuid(self):
        """Test UUID generation."""
        gen = PrimitiveGenerator(seed=42)
        values = gen.generate_uuid(5)
        
        assert len(values) == 5
        assert all(isinstance(v, str) for v in values)
        assert all(len(v) == 36 for v in values)  # UUID string length
        assert len(set(values)) == 5  # All unique
    
    def test_generate_int(self):
        """Test integer generation."""
        gen = PrimitiveGenerator(seed=42)
        values = gen.generate_int(100, min_val=10, max_val=20)
        
        assert len(values) == 100
        assert np.all(values >= 10)
        assert np.all(values <= 20)
        assert all(isinstance(v, (int, np.integer)) for v in values)
    
    def test_generate_float(self):
        """Test float generation."""
        gen = PrimitiveGenerator(seed=42)
        values = gen.generate_float(100, min_val=0.0, max_val=1.0, precision=2)
        
        assert len(values) == 100
        assert np.all(values >= 0.0)
        assert np.all(values <= 1.0)
        assert all(isinstance(v, (float, np.floating)) for v in values)
    
    def test_generate_decimal(self):
        """Test decimal generation."""
        gen = PrimitiveGenerator(seed=42)
        values = gen.generate_decimal(10, min_val=0, max_val=100, precision=10, scale=2)
        
        assert len(values) == 10
        assert all(isinstance(v, Decimal) for v in values)
        assert all(v >= 0 for v in values)
        assert all(v <= 100 for v in values)
    
    def test_generate_string(self):
        """Test string generation."""
        gen = PrimitiveGenerator(seed=42)
        values = gen.generate_string(10, min_length=5, max_length=10, prefix="test_")
        
        assert len(values) == 10
        assert all(isinstance(v, str) for v in values)
        assert all(v.startswith("test_") for v in values)
        assert all(5 <= len(v) <= 10 for v in values)
    
    def test_generate_bool(self):
        """Test boolean generation."""
        gen = PrimitiveGenerator(seed=42)
        values = gen.generate_bool(1000, true_pct=0.3)
        
        assert len(values) == 1000
        true_count = np.sum(values)
        true_pct = true_count / 1000
        
        # Should be approximately 30% True
        assert 0.2 < true_pct < 0.4
    
    def test_generate_enum(self):
        """Test enum generation."""
        gen = PrimitiveGenerator(seed=42)
        values = gen.generate_enum(1000, ["red", "green", "blue"], weights=[50, 30, 20])
        
        assert len(values) == 1000
        
        red_count = np.sum(values == "red")
        green_count = np.sum(values == "green") 
        blue_count = np.sum(values == "blue")
        
        # Red should appear most often
        assert red_count > green_count > blue_count
    
    def test_apply_nullable(self):
        """Test nullable constraint application."""
        gen = PrimitiveGenerator(seed=42)
        values = [1, 2, 3, 4, 5] * 100  # 500 values
        
        nullable_values = gen.apply_nullable(values, nullable=True, null_pct=0.1)
        
        null_count = sum(1 for v in nullable_values if v is None)
        null_pct = null_count / len(nullable_values)
        
        # Should be approximately 10% null
        assert 0.05 < null_pct < 0.15


class TestSemanticGenerator:
    """Test suite for SemanticGenerator."""
    
    def test_generate_names(self):
        """Test name generation."""
        gen = SemanticGenerator(seed=42)
        values = gen.generate_values(10, "name")
        
        assert len(values) == 10
        assert all(isinstance(v, str) for v in values)
        assert all(len(v) > 0 for v in values)
    
    def test_generate_emails(self):
        """Test email generation."""
        gen = SemanticGenerator(seed=42)
        values = gen.generate_values(10, "email")
        
        assert len(values) == 10
        assert all(isinstance(v, str) for v in values)
        assert all("@" in v for v in values)
    
    def test_generate_unique_emails(self):
        """Test unique email generation."""
        gen = SemanticGenerator(seed=42)
        values = gen.generate_unique_values(10, "email")
        
        assert len(values) == 10
        assert len(set(values)) == 10  # All unique
        assert all("@" in str(v) for v in values)
    
    def test_unsupported_type_fails(self):
        """Test that unsupported semantic type fails."""
        gen = SemanticGenerator(seed=42)
        
        with pytest.raises(ValueError, match="Unsupported semantic type"):
            gen.generate_values(10, "invalid_type")


class TestTemporalGenerator:
    """Test suite for TemporalGenerator."""
    
    def test_generate_datetime(self):
        """Test datetime generation."""
        gen = TemporalGenerator(seed=42)
        values = gen.generate_datetime(10, start="2023-01-01", end="2023-12-31")
        
        assert len(values) == 10
        assert all(isinstance(v, datetime) for v in values)
        
        start_dt = datetime(2023, 1, 1)
        end_dt = datetime(2023, 12, 31)
        assert all(start_dt <= v <= end_dt for v in values)
    
    def test_generate_date(self):
        """Test date generation."""
        gen = TemporalGenerator(seed=42)
        values = gen.generate_date(10, start="2023-01-01", end="2023-12-31")
        
        assert len(values) == 10
        assert all(isinstance(v, date) for v in values)
        
        start_date = date(2023, 1, 1)
        end_date = date(2023, 12, 31)
        assert all(start_date <= v <= end_date for v in values)
    
    def test_invalid_date_range_fails(self):
        """Test that invalid date range fails."""
        gen = TemporalGenerator(seed=42)
        
        with pytest.raises(ValueError, match="must be before"):
            gen.generate_datetime(10, start="2023-12-31", end="2023-01-01")


class TestReferenceGenerator:
    """Test suite for ReferenceGenerator."""
    
    def test_reference_pool_creation(self):
        """Test reference pool creation and sampling."""
        gen = ReferenceGenerator(seed=42)
        
        # Register a pool
        values = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
        gen.register_pool("users.id", values)
        
        # Generate references
        refs = gen.generate_references(100, "users", "id")
        
        assert len(refs) == 100
        assert all(ref in values for ref in refs)
    
    def test_zipf_distribution_references(self):
        """Test references with Zipf distribution."""
        gen = ReferenceGenerator(seed=42)
        
        values = list(range(1, 101))  # 1 to 100
        gen.register_pool("users.id", values, distribution="zipf")
        
        refs = gen.generate_references(1000, "users", "id", distribution="zipf")
        
        # Lower values should appear more often with Zipf
        low_count = sum(1 for ref in refs if ref <= 10)
        high_count = sum(1 for ref in refs if ref > 90)
        
        assert low_count > high_count
    
    def test_unique_references(self):
        """Test unique reference generation."""
        gen = ReferenceGenerator(seed=42)
        
        values = list(range(1, 21))  # 1 to 20
        gen.register_pool("users.id", values)
        
        refs = gen.generate_references(10, "users", "id", unique=True)
        
        assert len(refs) == 10
        assert len(set(refs)) == 10  # All unique
    
    def test_missing_pool_fails(self):
        """Test that missing reference pool fails."""
        gen = ReferenceGenerator(seed=42)
        
        with pytest.raises(ValueError, match="No reference pool registered"):
            gen.generate_references(10, "missing", "id")