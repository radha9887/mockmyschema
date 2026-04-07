"""Reference (foreign key) generator with pool management."""

import numpy as np
from typing import List, Any, Dict, Optional, Set

from .distribution import DistributionGenerator


class ReferencePool:
    """Manages a pool of reference values for foreign key generation."""
    
    def __init__(self, values: List[Any], distribution: str = "uniform"):
        """
        Initialize reference pool.
        
        Args:
            values: Available reference values
            distribution: Distribution for selecting references
        """
        self.values = np.array(values)
        self.distribution = distribution.lower()
        self.size = len(values)
        
        if self.size == 0:
            raise ValueError("Reference pool cannot be empty")
    
    def sample(self, size: int, dist_gen: DistributionGenerator, 
              allow_duplicates: bool = True) -> np.ndarray:
        """
        Sample values from the pool.
        
        Args:
            size: Number of values to sample
            dist_gen: Distribution generator instance
            allow_duplicates: Whether to allow duplicate references
            
        Returns:
            Array of sampled values
        """
        if not allow_duplicates and size > self.size:
            raise ValueError(f"Cannot sample {size} unique values from pool of size {self.size}")
        
        if self.distribution == "uniform":
            indices = dist_gen.rng.choice(self.size, size=size, replace=allow_duplicates)
        elif self.distribution == "zipf":
            # Zipf distribution favors earlier/smaller indices (popular values)
            zipf_values = dist_gen.zipf(size, a=2.0, max_val=self.size)
            # Convert to 0-based indices
            indices = np.clip(zipf_values - 1, 0, self.size - 1)
        elif self.distribution == "normal":
            # Normal distribution around the middle of the pool
            mean = self.size / 2
            std = self.size / 6  # 99.7% of values within the pool
            values = dist_gen.normal(size, mean=mean, std=std, min_val=0, max_val=self.size-1)
            indices = np.round(values).astype(int)
        elif self.distribution == "exponential":
            # Exponential distribution favoring early values
            scale = self.size / 4
            values = dist_gen.exponential(size, scale=scale, min_val=0, max_val=self.size-1)
            indices = np.round(values).astype(int)
        else:
            # Default to uniform
            indices = dist_gen.rng.choice(self.size, size=size, replace=allow_duplicates)
        
        return self.values[indices]
    
    def get_unique_sample(self, size: int, dist_gen: DistributionGenerator) -> np.ndarray:
        """Get a unique sample from the pool."""
        return self.sample(size, dist_gen, allow_duplicates=False)


class ReferenceGenerator:
    """Generates foreign key references using pool management."""
    
    def __init__(self, seed: Optional[int] = None):
        """Initialize with optional random seed."""
        self.dist_gen = DistributionGenerator(seed)
        self.pools: Dict[str, ReferencePool] = {}
        self.generated_sequences: Dict[str, List[Any]] = {}
    
    def register_pool(self, table_column: str, values: List[Any], 
                     distribution: str = "uniform"):
        """
        Register a reference pool for a table.column.
        
        Args:
            table_column: Format "table.column"
            values: Available reference values
            distribution: Distribution for sampling
        """
        if not values:
            raise ValueError(f"Cannot register empty pool for {table_column}")
        
        self.pools[table_column] = ReferencePool(values, distribution)
    
    def generate_references(self, size: int, target_table: str, target_column: str,
                          distribution: str = "uniform", 
                          unique: bool = False) -> List[Any]:
        """
        Generate foreign key references.
        
        Args:
            size: Number of references to generate
            target_table: Target table name
            target_column: Target column name
            distribution: Distribution for sampling references
            unique: Whether references should be unique
            
        Returns:
            List of reference values
        """
        pool_key = f"{target_table}.{target_column}"
        
        if pool_key not in self.pools:
            raise ValueError(f"No reference pool registered for {pool_key}")
        
        pool = self.pools[pool_key]
        
        # Update distribution if specified
        if distribution != "uniform":
            pool.distribution = distribution
        
        # Generate references
        if unique:
            references = pool.get_unique_sample(size, self.dist_gen)
        else:
            references = pool.sample(size, self.dist_gen)
        
        return references.tolist()
    
    def generate_with_constraints(self, column_def, size: int) -> List[Any]:
        """
        Generate references based on column definition.
        
        Args:
            column_def: ColumnDef with ref type and constraints
            size: Number of references to generate
            
        Returns:
            List of reference values
        """
        if column_def.type != "ref":
            raise ValueError(f"Column {column_def.name} is not a reference type")
        
        if not column_def.table or not column_def.column:
            raise ValueError(f"Reference column {column_def.name} missing table or column specification")
        
        return self.generate_references(
            size=size,
            target_table=column_def.table,
            target_column=column_def.column,
            distribution=column_def.distribution or "uniform",
            unique=column_def.unique
        )
    
    def create_pool_from_sequence(self, table_column: str, start: int, count: int,
                                step: int = 1, distribution: str = "uniform"):
        """
        Create a reference pool from a sequence (like auto-increment).
        
        Args:
            table_column: Format "table.column"
            start: Starting value
            count: Number of values in sequence
            step: Step size
            distribution: Distribution for sampling
        """
        values = list(range(start, start + count * step, step))
        self.register_pool(table_column, values, distribution)
    
    def create_pool_from_generated(self, table_column: str, values: List[Any],
                                 distribution: str = "uniform"):
        """
        Create a reference pool from previously generated values.
        
        Args:
            table_column: Format "table.column"
            values: Generated values to use as reference pool
            distribution: Distribution for sampling
        """
        # Remove None/null values
        clean_values = [v for v in values if v is not None]
        
        if not clean_values:
            raise ValueError(f"No non-null values available for reference pool {table_column}")
        
        self.register_pool(table_column, clean_values, distribution)
    
    def get_pool_size(self, table_column: str) -> int:
        """Get the size of a reference pool."""
        if table_column not in self.pools:
            return 0
        return self.pools[table_column].size
    
    def pool_exists(self, table_column: str) -> bool:
        """Check if a reference pool exists."""
        return table_column in self.pools
    
    def get_pool_sample(self, table_column: str, sample_size: int = 10) -> List[Any]:
        """Get a sample of values from a pool for preview/debugging."""
        if table_column not in self.pools:
            return []
        
        pool = self.pools[table_column]
        sample_size = min(sample_size, pool.size)
        
        indices = self.dist_gen.rng.choice(pool.size, size=sample_size, replace=False)
        return pool.values[indices].tolist()
    
    def validate_reference_integrity(self, references: List[Any], 
                                   table_column: str) -> tuple[bool, List[str]]:
        """
        Validate that all references exist in the target pool.
        
        Args:
            references: List of reference values to validate
            table_column: Target table.column
            
        Returns:
            Tuple of (is_valid, list_of_errors)
        """
        if table_column not in self.pools:
            return False, [f"Reference pool {table_column} not found"]
        
        pool = self.pools[table_column]
        pool_values = set(pool.values)
        
        errors = []
        for i, ref in enumerate(references):
            if ref is not None and ref not in pool_values:
                errors.append(f"Reference at index {i} (value: {ref}) not found in {table_column}")
        
        return len(errors) == 0, errors
    
    def get_reference_stats(self, table_column: str) -> Dict[str, Any]:
        """Get statistics about a reference pool."""
        if table_column not in self.pools:
            return {}
        
        pool = self.pools[table_column]
        values = pool.values
        
        stats = {
            "size": pool.size,
            "distribution": pool.distribution,
            "data_type": type(values[0]).__name__ if pool.size > 0 else "unknown",
            "sample_values": values[:5].tolist() if pool.size > 0 else [],
        }
        
        # Add numeric stats if values are numeric
        try:
            if pool.size > 0 and isinstance(values[0], (int, float)):
                stats.update({
                    "min_value": float(np.min(values)),
                    "max_value": float(np.max(values)),
                    "mean_value": float(np.mean(values)),
                })
        except:
            pass
        
        return stats
    
    def clear_pools(self):
        """Clear all reference pools."""
        self.pools.clear()
        self.generated_sequences.clear()
    
    def clear_pool(self, table_column: str):
        """Clear a specific reference pool."""
        if table_column in self.pools:
            del self.pools[table_column]
        if table_column in self.generated_sequences:
            del self.generated_sequences[table_column]