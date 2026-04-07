"""Primitive data type generators."""

import uuid
import string
import numpy as np
from decimal import Decimal, getcontext
from typing import List, Optional, Union, Any

from .distribution import DistributionGenerator


class PrimitiveGenerator:
    """Generates primitive data types with various constraints and distributions."""
    
    def __init__(self, seed: Optional[int] = None):
        """Initialize with optional random seed."""
        self.dist_gen = DistributionGenerator(seed)
        self.rng = np.random.default_rng(seed)
        
        # Set decimal precision for high-precision decimal generation
        getcontext().prec = 28
    
    def generate_sequence(self, size: int, start: int = 1, step: int = 1) -> np.ndarray:
        """Generate sequence (auto-increment) values."""
        return np.arange(start, start + size * step, step, dtype=np.int64)
    
    def generate_uuid(self, size: int) -> List[str]:
        """Generate UUID v4 strings."""
        return [str(uuid.uuid4()) for _ in range(size)]
    
    def generate_int(self, size: int, min_val: int = 0, max_val: int = 100,
                    distribution: str = "uniform", **dist_params) -> np.ndarray:
        """Generate integer values with specified distribution and bounds."""
        if distribution == "uniform":
            return self.dist_gen.uniform_int(size, min_val, max_val)
        else:
            # Apply distribution then convert to int and clip
            values = self.dist_gen.apply_distribution(size, distribution, 
                                                    min_val=min_val, max_val=max_val, 
                                                    **dist_params)
            return np.clip(np.round(values), min_val, max_val).astype(np.int64)
    
    def generate_float(self, size: int, min_val: float = 0.0, max_val: float = 1.0,
                      precision: Optional[int] = None, distribution: str = "uniform", 
                      **dist_params) -> np.ndarray:
        """Generate float values with specified distribution, bounds, and precision."""
        values = self.dist_gen.apply_distribution(size, distribution,
                                                min_val=min_val, max_val=max_val,
                                                **dist_params)
        
        # Apply precision if specified
        if precision is not None:
            values = np.round(values, precision)
            
        return values
    
    def generate_decimal(self, size: int, min_val: Union[str, float, int] = 0,
                        max_val: Union[str, float, int] = 1, precision: int = 10,
                        scale: int = 2, distribution: str = "uniform",
                        **dist_params) -> List[Decimal]:
        """Generate high-precision decimal values."""
        # Convert bounds to float for numpy operations
        min_float = float(min_val)
        max_float = float(max_val)
        
        # Generate float values first
        float_values = self.dist_gen.apply_distribution(size, distribution,
                                                      min_val=min_float, max_val=max_float,
                                                      **dist_params)
        
        # Convert to decimal with proper precision and scale
        decimals = []
        for val in float_values:
            # Round to specified scale
            rounded_val = round(float(val), scale)
            decimal_val = Decimal(str(rounded_val))
            decimals.append(decimal_val)
        
        return decimals
    
    def generate_string(self, size: int, min_length: int = 5, max_length: int = 20,
                       prefix: str = "", suffix: str = "", 
                       charset: str = None) -> List[str]:
        """Generate random string values."""
        if charset is None:
            charset = string.ascii_letters + string.digits
        
        strings = []
        for _ in range(size):
            # Random length between min and max
            length = self.rng.integers(min_length, max_length + 1)
            # Account for prefix/suffix in the content length
            content_length = max(1, length - len(prefix) - len(suffix))
            
            # Generate random content
            content = ''.join(self.rng.choice(list(charset), content_length))
            full_string = prefix + content + suffix
            strings.append(full_string)
        
        return strings
    
    def generate_bool(self, size: int, true_pct: float = 0.5) -> np.ndarray:
        """Generate boolean values with specified probability of True."""
        true_pct = max(0.0, min(1.0, true_pct))  # Clamp between 0 and 1
        return self.rng.random(size) < true_pct
    
    def generate_enum(self, size: int, values: List[Any], 
                     weights: Optional[List[float]] = None) -> np.ndarray:
        """Generate enum values from a list with optional weights."""
        if not values:
            raise ValueError("Enum values list cannot be empty")
        
        if weights:
            if len(weights) != len(values):
                raise ValueError("Weights count must match values count")
            return self.dist_gen.weighted_choice(size, values, weights)
        else:
            # Equal probability for all values
            return self.dist_gen.choice(size, values)
    
    def generate_with_constraints(self, column_def, size: int) -> Union[np.ndarray, List[Any]]:
        """
        Generate values for a column based on its definition and constraints.
        
        Args:
            column_def: ColumnDef instance with type and constraints
            size: Number of values to generate
            
        Returns:
            Generated values as numpy array or list
        """
        col_type = column_def.type.lower()
        
        if col_type == "sequence":
            return self.generate_sequence(size, 
                                        start=column_def.min_value or 1,
                                        step=column_def.extra_params.get("step", 1))
        
        elif col_type == "uuid":
            return self.generate_uuid(size)
        
        elif col_type == "int":
            return self.generate_int(size,
                                   min_val=column_def.min_value or 0,
                                   max_val=column_def.max_value or 100,
                                   distribution=column_def.distribution or "uniform")
        
        elif col_type == "float":
            return self.generate_float(size,
                                     min_val=column_def.min_value or 0.0,
                                     max_val=column_def.max_value or 1.0,
                                     precision=column_def.precision,
                                     distribution=column_def.distribution or "uniform")
        
        elif col_type == "decimal":
            return self.generate_decimal(size,
                                       min_val=column_def.min_value or 0,
                                       max_val=column_def.max_value or 1,
                                       precision=column_def.precision or 10,
                                       scale=column_def.scale or 2,
                                       distribution=column_def.distribution or "uniform")
        
        elif col_type == "string":
            return self.generate_string(size,
                                      min_length=column_def.min_length or 5,
                                      max_length=column_def.max_length or 20,
                                      prefix=column_def.prefix or "",
                                      suffix=column_def.suffix or "")
        
        elif col_type == "bool":
            return self.generate_bool(size, column_def.true_pct or 0.5)
        
        elif col_type == "enum":
            if not column_def.values:
                raise ValueError(f"Enum column {column_def.name} missing values list")
            return self.generate_enum(size, column_def.values, column_def.weights)
        
        else:
            raise ValueError(f"Unsupported primitive type: {col_type}")
    
    def apply_nullable(self, values: Union[np.ndarray, List], nullable: bool = True,
                      null_pct: float = 0.05) -> Union[np.ndarray, List]:
        """Apply nullable constraint by replacing some values with None."""
        if not nullable or null_pct <= 0:
            return values
        
        null_pct = max(0.0, min(1.0, null_pct))  # Clamp between 0 and 1
        is_list = isinstance(values, list)
        
        if is_list:
            result = values.copy()
            null_indices = self.rng.random(len(values)) < null_pct
            for i, should_null in enumerate(null_indices):
                if should_null:
                    result[i] = None
            return result
        else:
            # numpy array - convert to object array to hold None values
            result = values.astype(object)
            null_mask = self.rng.random(len(values)) < null_pct
            result[null_mask] = None
            return result