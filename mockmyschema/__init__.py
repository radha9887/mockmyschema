"""MockMySchema - Generate realistic mock data from YAML schema definitions.

A powerful Python CLI tool that reads YAML schema definitions and generates
realistic CSV data with proper foreign key relationships, unique constraints,
and statistical distributions. Designed to scale to millions of rows efficiently.
"""

__version__ = "1.0.0"
__author__ = "MockMySchema Contributors"
__email__ = "contributors@mockmyschema.dev"
__license__ = "MIT"

from .schema.models import ColumnDef, SchemaDef, TableDef
from .generators.engine import GenerationEngine

__all__ = [
    "ColumnDef",
    "SchemaDef", 
    "TableDef",
    "GenerationEngine",
]