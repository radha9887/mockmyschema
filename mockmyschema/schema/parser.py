"""YAML schema parser and validator."""

import yaml
from pathlib import Path
from typing import Dict, Any, Union

from .models import ColumnDef, TableDef, SchemaDef


class SchemaValidationError(Exception):
    """Raised when schema validation fails."""
    pass


class SchemaParser:
    """Parses and validates YAML schema files."""
    
    SUPPORTED_TYPES = {
        "sequence", "uuid", "int", "float", "decimal", "string", "bool", "enum",
        "datetime", "date", "name", "first_name", "last_name", "email", "phone",
        "address", "city", "country", "company", "text", "ref"
    }
    
    SUPPORTED_DISTRIBUTIONS = {
        "uniform", "normal", "lognormal", "zipf", "weighted", "exponential", "beta", "pareto"
    }
    
    def __init__(self):
        """Initialize the parser."""
        pass
    
    def parse_file(self, file_path: Union[str, Path]) -> SchemaDef:
        """Parse a YAML schema file."""
        file_path = Path(file_path)
        
        if not file_path.exists():
            raise SchemaValidationError(f"Schema file not found: {file_path}")
            
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise SchemaValidationError(f"Invalid YAML in {file_path}: {e}")
        except Exception as e:
            raise SchemaValidationError(f"Error reading {file_path}: {e}")
            
        return self.parse_dict(data)
    
    def parse_dict(self, data: Dict[str, Any]) -> SchemaDef:
        """Parse a dictionary representation of a schema."""
        if not isinstance(data, dict):
            raise SchemaValidationError("Schema must be a YAML object/dictionary")
            
        # Validate required fields
        if "version" not in data:
            raise SchemaValidationError("Schema missing required field: version")
        if "tables" not in data:
            raise SchemaValidationError("Schema missing required field: tables")
            
        # Parse tables
        tables = {}
        for table_name, table_data in data["tables"].items():
            tables[table_name] = self._parse_table(table_name, table_data, data.get("locale", "en_US"))
            
        # Create schema object
        schema = SchemaDef(
            version=data["version"],
            tables=tables,
            locale=data.get("locale", "en_US"),
            default_chunk_size=data.get("default_chunk_size", 100_000),
            seed=data.get("seed")
        )
        
        # Validate references
        self._validate_references(schema)
        
        return schema
    
    def _parse_table(self, table_name: str, table_data: Dict[str, Any], default_locale: str) -> TableDef:
        """Parse a table definition."""
        if not isinstance(table_data, dict):
            raise SchemaValidationError(f"Table {table_name} must be an object")
            
        # Validate required fields
        if "rows" not in table_data:
            raise SchemaValidationError(f"Table {table_name} missing required field: rows")
        if "columns" not in table_data:
            raise SchemaValidationError(f"Table {table_name} missing required field: columns")
            
        # Parse rows
        rows = table_data["rows"]
        if not isinstance(rows, int) or rows <= 0:
            raise SchemaValidationError(f"Table {table_name}: rows must be a positive integer")
            
        # Parse columns
        columns = {}
        column_data = table_data["columns"]
        if not isinstance(column_data, dict):
            raise SchemaValidationError(f"Table {table_name}: columns must be an object")
            
        for col_name, col_data in column_data.items():
            columns[col_name] = self._parse_column(table_name, col_name, col_data, default_locale)

        try:
            return TableDef(
                name=table_name,
                rows=rows,
                columns=columns,
                chunk_size=table_data.get("chunk_size", 100_000)
            )
        except ValueError as e:
            raise SchemaValidationError(str(e))
    
    def _parse_column(self, table_name: str, col_name: str, col_data: Dict[str, Any], default_locale: str) -> ColumnDef:
        """Parse a column definition."""
        if not isinstance(col_data, dict):
            raise SchemaValidationError(f"Column {table_name}.{col_name} must be an object")
            
        # Validate required fields
        if "type" not in col_data:
            raise SchemaValidationError(f"Column {table_name}.{col_name} missing required field: type")
            
        col_type = col_data["type"]
        if col_type not in self.SUPPORTED_TYPES:
            raise SchemaValidationError(
                f"Column {table_name}.{col_name}: unsupported type '{col_type}'. "
                f"Supported types: {', '.join(sorted(self.SUPPORTED_TYPES))}"
            )
            
        # Validate distribution if specified
        distribution = col_data.get("distribution", "uniform")
        if distribution not in self.SUPPORTED_DISTRIBUTIONS:
            raise SchemaValidationError(
                f"Column {table_name}.{col_name}: unsupported distribution '{distribution}'. "
                f"Supported distributions: {', '.join(sorted(self.SUPPORTED_DISTRIBUTIONS))}"
            )
        
        # Extract all known parameters
        try:
            column = ColumnDef(
                name=col_name,
                type=col_type,
                primary_key=col_data.get("primary_key", False),
                unique=col_data.get("unique", False),
                nullable=col_data.get("nullable", True),

                # Numeric parameters
                min_value=col_data.get("min") or col_data.get("min_value"),
                max_value=col_data.get("max") or col_data.get("max_value"),
                precision=col_data.get("precision"),
                scale=col_data.get("scale"),

                # String parameters
                min_length=col_data.get("min_length"),
                max_length=col_data.get("max_length"),
                prefix=col_data.get("prefix"),
                suffix=col_data.get("suffix"),

                # Boolean parameters
                true_pct=col_data.get("true_pct"),

                # Enum parameters
                values=col_data.get("values"),
                weights=col_data.get("weights"),

                # Temporal parameters
                start=col_data.get("start"),
                end=col_data.get("end"),
                after=col_data.get("after"),

                # Reference parameters
                table=col_data.get("table"),
                column=col_data.get("column"),

                # Distribution
                distribution=distribution,

                # Locale
                locale=col_data.get("locale", default_locale),
            )
        except ValueError as e:
            raise SchemaValidationError(str(e))
        
        # Store any extra parameters
        known_params = {
            "type", "primary_key", "unique", "nullable", "min", "max", "min_value", "max_value",
            "precision", "scale", "min_length", "max_length", "prefix", "suffix", "true_pct",
            "values", "weights", "start", "end", "after", "table", "column", "distribution", "locale"
        }
        column.extra_params = {k: v for k, v in col_data.items() if k not in known_params}
        
        return column
    
    def _validate_references(self, schema: SchemaDef):
        """Validate that all foreign key references are valid."""
        for table_name, table in schema.tables.items():
            for column in table.get_foreign_key_columns():
                # Check target table exists
                if column.table not in schema.tables:
                    raise SchemaValidationError(
                        f"Column {table_name}.{column.name} references unknown table '{column.table}'"
                    )
                
                # Check target column exists
                target_table = schema.tables[column.table]
                if column.column not in target_table.columns:
                    raise SchemaValidationError(
                        f"Column {table_name}.{column.name} references unknown column "
                        f"'{column.table}.{column.column}'"
                    )
                
                # Check target column is primary key or unique
                target_column = target_table.columns[column.column]
                if not (target_column.primary_key or target_column.unique):
                    raise SchemaValidationError(
                        f"Column {table_name}.{column.name} references "
                        f"'{column.table}.{column.column}' which is not a primary key or unique column"
                    )
    
    def _validate_temporal_references(self, schema: SchemaDef):
        """Validate that temporal 'after' references are valid."""
        for table_name, table in schema.tables.items():
            for column in table.columns.values():
                if column.after:
                    # Parse the reference (table.column format)
                    if "." not in column.after:
                        raise SchemaValidationError(
                            f"Column {table_name}.{column.name}: 'after' reference must be in format 'table.column'"
                        )
                    
                    ref_table, ref_column = column.after.split(".", 1)
                    
                    # Check referenced table exists
                    if ref_table not in schema.tables:
                        raise SchemaValidationError(
                            f"Column {table_name}.{column.name} 'after' references unknown table '{ref_table}'"
                        )
                    
                    # Check referenced column exists
                    if ref_column not in schema.tables[ref_table].columns:
                        raise SchemaValidationError(
                            f"Column {table_name}.{column.name} 'after' references unknown column "
                            f"'{ref_table}.{ref_column}'"
                        )
                    
                    # Check referenced column is temporal
                    ref_col = schema.tables[ref_table].columns[ref_column]
                    if ref_col.type not in ("datetime", "date"):
                        raise SchemaValidationError(
                            f"Column {table_name}.{column.name} 'after' references "
                            f"'{ref_table}.{ref_column}' which is not a temporal type"
                        )