"""Data models for schema definitions."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union


@dataclass
class ColumnDef:
    """Definition of a single column in a table."""
    
    name: str
    type: str
    primary_key: bool = False
    unique: bool = False
    nullable: bool = True
    
    # Type-specific parameters
    min_value: Optional[Union[int, float]] = None
    max_value: Optional[Union[int, float]] = None
    precision: Optional[int] = None
    scale: Optional[int] = None
    min_length: Optional[int] = None
    max_length: Optional[int] = None
    prefix: Optional[str] = None
    suffix: Optional[str] = None
    
    # Boolean parameters
    true_pct: Optional[float] = None
    
    # Enum parameters
    values: Optional[List[str]] = None
    weights: Optional[List[float]] = None
    
    # Temporal parameters
    start: Optional[str] = None
    end: Optional[str] = None
    after: Optional[str] = None  # Reference to another column for ordering
    
    # Reference parameters
    table: Optional[str] = None
    column: Optional[str] = None
    
    # Distribution parameters
    distribution: Optional[str] = "uniform"
    
    # Faker locale for semantic types
    locale: Optional[str] = None
    
    # Additional parameters
    extra_params: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        """Post-initialization validation and normalization."""
        # Normalize distribution names
        if self.distribution:
            self.distribution = self.distribution.lower()
            
        # Set reasonable defaults for certain types
        if self.type == "string" and self.max_length is None:
            self.max_length = 50
            
        if self.type == "bool" and self.true_pct is None:
            self.true_pct = 0.5
            
        # Validate enum values and weights
        if self.type == "enum":
            if not self.values:
                raise ValueError(f"Column {self.name}: enum type requires 'values'")
            if self.weights:
                if len(self.weights) != len(self.values):
                    raise ValueError(f"Column {self.name}: weights count must match values count")
                # Normalize weights to sum to 100
                total = sum(self.weights)
                if total != 100:
                    self.weights = [w * 100 / total for w in self.weights]
                    
        # Validate reference columns
        if self.type == "ref":
            if not self.table or not self.column:
                raise ValueError(f"Column {self.name}: ref type requires 'table' and 'column'")


@dataclass
class TableDef:
    """Definition of a table with its columns and metadata."""
    
    name: str
    rows: int
    columns: Dict[str, ColumnDef]
    
    # Generation parameters
    chunk_size: int = 100_000
    
    def __post_init__(self):
        """Post-initialization validation."""
        if self.rows <= 0:
            raise ValueError(f"Table {self.name}: rows must be positive")
            
        if not self.columns:
            raise ValueError(f"Table {self.name}: must have at least one column")
            
        # Validate primary key exists
        pk_columns = [col for col in self.columns.values() if col.primary_key]
        if not pk_columns:
            raise ValueError(f"Table {self.name}: must have at least one primary key column")
        if len(pk_columns) > 1:
            raise ValueError(f"Table {self.name}: multiple primary keys not supported")
            
    def get_primary_key_column(self) -> ColumnDef:
        """Get the primary key column."""
        for col in self.columns.values():
            if col.primary_key:
                return col
        raise ValueError(f"Table {self.name}: no primary key found")
        
    def get_foreign_key_columns(self) -> List[ColumnDef]:
        """Get all foreign key columns."""
        return [col for col in self.columns.values() if col.type == "ref"]
        
    def get_unique_columns(self) -> List[ColumnDef]:
        """Get all columns with unique constraints."""
        return [col for col in self.columns.values() if col.unique]


@dataclass
class SchemaDef:
    """Complete schema definition with metadata and tables."""
    
    version: str
    tables: Dict[str, TableDef]
    locale: str = "en_US"
    
    # Global generation parameters
    default_chunk_size: int = 100_000
    seed: Optional[int] = None
    
    def __post_init__(self):
        """Post-initialization validation."""
        if not self.tables:
            raise ValueError("Schema must have at least one table")
            
        # Validate version format
        if not self.version or not self.version.replace(".", "").isdigit():
            raise ValueError("Version must be in format 'x.y' or 'x.y.z'")
            
        # Set default chunk sizes if not specified
        for table in self.tables.values():
            if hasattr(table, 'chunk_size') and table.chunk_size is None:
                table.chunk_size = self.default_chunk_size
                
    def get_table(self, table_name: str) -> TableDef:
        """Get a table by name."""
        if table_name not in self.tables:
            raise ValueError(f"Table '{table_name}' not found in schema")
        return self.tables[table_name]
        
    def get_all_references(self) -> List[tuple[str, str, str, str]]:
        """Get all foreign key references as (source_table, source_column, target_table, target_column) tuples."""
        references = []
        for table_name, table in self.tables.items():
            for column in table.get_foreign_key_columns():
                references.append((table_name, column.name, column.table, column.column))
        return references