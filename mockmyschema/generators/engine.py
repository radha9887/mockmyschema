"""Main data generation engine that orchestrates all generators."""

import os
import sys
from typing import Dict, List, Any, Optional, Generator, Tuple
from pathlib import Path

from ..schema.models import SchemaDef, TableDef, ColumnDef
from ..schema.resolver import DependencyResolver
from ..writers.csv_writer import CSVWriter
from ..writers.sql_writer import SQLWriter
from .primitives import PrimitiveGenerator
from .semantic import SemanticGenerator
from .reference import ReferenceGenerator
from .temporal import TemporalGenerator


class GenerationEngine:
    """Main engine for generating mock data from schema definitions."""
    
    def __init__(self, schema: SchemaDef, output_dir: str = "./output",
                 seed: Optional[int] = None, verbose: bool = True,
                 output_format: str = "csv"):
        """
        Initialize the generation engine.

        Args:
            schema: Parsed schema definition
            output_dir: Output directory for generated files
            seed: Random seed for reproducible generation
            verbose: Whether to print progress information
            output_format: Output format - "csv", "sql", or "both"
        """
        self.schema = schema
        self.output_dir = Path(output_dir)
        self.seed = seed or schema.seed
        self.verbose = verbose
        self.output_format = output_format

        # Initialize generators
        self.primitive_gen = PrimitiveGenerator(seed=self.seed)
        self.semantic_gen = SemanticGenerator(locale=schema.locale, seed=self.seed)
        self.reference_gen = ReferenceGenerator(seed=self.seed)
        self.temporal_gen = TemporalGenerator(seed=self.seed)

        # Initialize dependency resolver
        self.resolver = DependencyResolver(schema)

        # Initialize writers
        self.writer = CSVWriter()
        self.sql_writer = SQLWriter()
        
        # Storage for generated data (for reference pools)
        self.generated_data: Dict[str, Dict[str, List[Any]]] = {}
        
        # Ensure output directory exists
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def generate_all(self) -> Dict[str, str]:
        """
        Generate data for all tables in the schema.
        
        Returns:
            Dictionary mapping table names to output file paths
        """
        if self.verbose:
            print(f"🚀 Starting data generation for {len(self.schema.tables)} tables...")
            print(f"📁 Output directory: {self.output_dir}")
            print(f"🌍 Locale: {self.schema.locale}")
            if self.seed:
                print(f"🎲 Random seed: {self.seed}")
            print()
        
        # Validate dependencies and get generation order
        try:
            self.resolver.validate_no_self_references()
            generation_order = self.resolver.get_generation_order()
        except Exception as e:
            if self.verbose:
                print(f"❌ Dependency validation failed: {e}")
            raise
        
        if self.verbose:
            print(f"📊 Table generation order: {' → '.join(generation_order)}")
            print()
        
        output_files = {}
        
        # Generate tables in dependency order
        for table_name in generation_order:
            table_def = self.schema.tables[table_name]
            
            if self.verbose:
                print(f"🔄 Generating table '{table_name}' ({table_def.rows:,} rows)...")
            
            try:
                output_file = self.generate_table(table_name)
                output_files[table_name] = output_file
                
                if self.verbose:
                    print(f"✅ Generated {table_name} → {output_file}")
                    print()
            except Exception as e:
                if self.verbose:
                    print(f"❌ Failed to generate table {table_name}: {e}")
                raise
        
        if self.verbose:
            print(f"🎉 Successfully generated {len(output_files)} tables!")
            print(f"📁 Files written to: {self.output_dir}")
        
        return output_files
    
    def generate_table(self, table_name: str) -> str:
        """
        Generate data for a single table.
        
        Args:
            table_name: Name of the table to generate
            
        Returns:
            Path to the generated CSV file
        """
        table_def = self.schema.tables[table_name]

        # Determine output files based on format
        output_files = []
        csv_file = self.output_dir / f"{table_name}.csv"
        sql_file = self.output_dir / f"{table_name}.sql"

        write_csv = self.output_format in ("csv", "both")
        write_sql = self.output_format in ("sql", "both")

        # Initialize storage for this table
        self.generated_data[table_name] = {}

        # Generate data in chunks
        total_rows = table_def.rows
        chunk_size = table_def.chunk_size

        header_written = False

        for chunk_start in range(0, total_rows, chunk_size):
            chunk_end = min(chunk_start + chunk_size, total_rows)
            chunk_rows = chunk_end - chunk_start

            if self.verbose and total_rows > chunk_size:
                progress = (chunk_end / total_rows) * 100
                print(f"  📦 Chunk {chunk_start:,}-{chunk_end:,} ({progress:.1f}%)")

            # Generate chunk data
            chunk_data = self._generate_table_chunk(table_def, chunk_rows)

            # Write CSV
            if write_csv:
                self.writer.write_chunk(
                    csv_file,
                    chunk_data,
                    write_header=not header_written
                )

            # Write SQL
            if write_sql:
                self.sql_writer.write_chunk(
                    sql_file,
                    chunk_data,
                    table_name=table_name,
                    write_header=not header_written
                )

            header_written = True

            # Store data for reference pools (only store a subset to save memory)
            if chunk_start == 0:  # Only store first chunk for reference pools
                for col_name, values in chunk_data.items():
                    self.generated_data[table_name][col_name] = values

        # Register reference pools for other tables to use
        self._register_reference_pools(table_name, table_def)

        if write_csv:
            output_files.append(str(csv_file))
        if write_sql:
            output_files.append(str(sql_file))

        return output_files[0] if len(output_files) == 1 else ", ".join(output_files)
    
    def _generate_table_chunk(self, table_def: TableDef, chunk_size: int) -> Dict[str, List[Any]]:
        """Generate a chunk of data for a table."""
        chunk_data = {}
        
        # Generate each column
        for col_name, col_def in table_def.columns.items():
            chunk_data[col_name] = self._generate_column_chunk(col_def, chunk_size, chunk_data)
        
        return chunk_data
    
    def _generate_column_chunk(self, col_def: ColumnDef, chunk_size: int, 
                              existing_data: Dict[str, List[Any]]) -> List[Any]:
        """Generate data for a single column chunk."""
        col_type = col_def.type.lower()
        
        try:
            # Handle different column types
            if col_type in ["sequence", "uuid", "int", "float", "decimal", "string", "bool", "enum"]:
                # Primitive types
                values = self.primitive_gen.generate_with_constraints(col_def, chunk_size)
                
            elif col_type in self.semantic_gen.get_supported_types():
                # Semantic types using Faker
                if col_def.unique:
                    values = self.semantic_gen.generate_unique_values(
                        chunk_size, col_type, locale=col_def.locale or self.schema.locale
                    )
                else:
                    values = self.semantic_gen.generate_with_constraints(col_def, chunk_size)
                
            elif col_type == "ref":
                # Reference/foreign key types
                values = self.reference_gen.generate_with_constraints(col_def, chunk_size)
                
            elif col_type in ["datetime", "date"]:
                # Temporal types
                reference_data = self._get_temporal_reference_data(col_def, existing_data, chunk_size)
                values = self.temporal_gen.generate_with_constraints(col_def, chunk_size, reference_data)
                
            else:
                raise ValueError(f"Unsupported column type: {col_type}")
            
            # Apply nullable constraint
            if col_def.nullable and not col_def.primary_key:
                null_pct = 0.05  # Default 5% null values
                values = self.primitive_gen.apply_nullable(values, col_def.nullable, null_pct)
            
            # Validate unique constraint for non-sequence types
            if col_def.unique and col_type != "sequence":
                values = self._ensure_uniqueness(values, col_def.name)
            
            return values if isinstance(values, list) else values.tolist()
            
        except Exception as e:
            raise ValueError(f"Error generating column {col_def.name}: {e}")
    
    def _register_reference_pools(self, table_name: str, table_def: TableDef):
        """Register reference pools for columns that can be referenced."""
        for col_name, col_def in table_def.columns.items():
            if col_def.primary_key or col_def.unique:
                pool_key = f"{table_name}.{col_name}"
                
                if table_name in self.generated_data and col_name in self.generated_data[table_name]:
                    values = self.generated_data[table_name][col_name]
                    
                    # For sequence types with large tables, create pool from range instead of storing all values
                    if col_def.type == "sequence" and table_def.rows > 100_000:
                        start_val = col_def.min_value or 1
                        self.reference_gen.create_pool_from_sequence(
                            pool_key, start_val, table_def.rows, distribution="uniform"
                        )
                    else:
                        self.reference_gen.create_pool_from_generated(
                            pool_key, values, distribution="uniform"
                        )
                    
                    if self.verbose:
                        print(f"  🔗 Registered reference pool: {pool_key} ({len(values):,} values)")
    
    def _get_temporal_reference_data(self, col_def: ColumnDef, 
                                   existing_data: Dict[str, List[Any]], chunk_size: int) -> Optional[Dict[str, List[Any]]]:
        """Get reference data for temporal 'after' constraints."""
        if not col_def.after:
            return None
        
        if "." not in col_def.after:
            return None
        
        ref_table, ref_column = col_def.after.split(".", 1)
        
        # Check if reference is within the same table (current chunk)
        if ref_column in existing_data:
            ref_values = existing_data[ref_column]
            # Ensure the reference data matches chunk size
            if len(ref_values) == chunk_size:
                return {ref_table: {ref_column: ref_values}}
        
        # Check if reference is from a previously generated table
        if ref_table in self.generated_data and ref_column in self.generated_data[ref_table]:
            ref_values = self.generated_data[ref_table][ref_column]
            # If we have fewer reference values than needed, repeat them
            if len(ref_values) < chunk_size:
                # Repeat the reference values to match chunk size
                repeated_values = []
                for i in range(chunk_size):
                    repeated_values.append(ref_values[i % len(ref_values)])
                return {ref_table: {ref_column: repeated_values}}
            elif len(ref_values) >= chunk_size:
                # Use first chunk_size values
                return {ref_table: {ref_column: ref_values[:chunk_size]}}
        
        return None
    
    def _ensure_uniqueness(self, values: List[Any], column_name: str) -> List[Any]:
        """Ensure values are unique by appending numbers to duplicates."""
        seen = set()
        unique_values = []
        
        for i, value in enumerate(values):
            if value is None:
                unique_values.append(value)
                continue
                
            original_value = value
            counter = 1
            
            while value in seen:
                if isinstance(original_value, str):
                    value = f"{original_value}_{counter}"
                elif isinstance(original_value, (int, float)):
                    value = original_value + counter
                else:
                    value = f"{original_value}_{counter}"
                counter += 1
            
            seen.add(value)
            unique_values.append(value)
        
        return unique_values
    
    def get_generation_stats(self) -> Dict[str, Any]:
        """Get statistics about the generation process."""
        total_rows = sum(table.rows for table in self.schema.tables.values())
        total_tables = len(self.schema.tables)
        
        table_stats = {}
        for table_name, table_def in self.schema.tables.items():
            table_stats[table_name] = {
                "rows": table_def.rows,
                "columns": len(table_def.columns),
                "primary_keys": len([col for col in table_def.columns.values() if col.primary_key]),
                "foreign_keys": len(table_def.get_foreign_key_columns()),
                "unique_constraints": len(table_def.get_unique_columns()),
            }
        
        return {
            "total_tables": total_tables,
            "total_rows": total_rows,
            "total_columns": sum(len(table.columns) for table in self.schema.tables.values()),
            "output_directory": str(self.output_dir),
            "schema_version": self.schema.version,
            "locale": self.schema.locale,
            "seed": self.seed,
            "table_stats": table_stats,
            "generation_order": self.resolver.get_generation_order(),
        }
    
    def validate_output(self, output_files: Dict[str, str]) -> Dict[str, Any]:
        """Validate the generated output files."""
        validation_results = {}
        
        for table_name, file_path in output_files.items():
            file_path_obj = Path(file_path)
            
            result = {
                "exists": file_path_obj.exists(),
                "size_bytes": file_path_obj.stat().st_size if file_path_obj.exists() else 0,
                "estimated_rows": 0,
            }
            
            # Estimate row count from file size (rough estimate)
            if result["exists"] and result["size_bytes"] > 0:
                # Rough estimate: assume average 100 bytes per row
                result["estimated_rows"] = max(1, result["size_bytes"] // 100)
            
            validation_results[table_name] = result
        
        return validation_results