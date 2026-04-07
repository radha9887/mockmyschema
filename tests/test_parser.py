"""Tests for schema parser."""

import pytest
import yaml
from pathlib import Path
from mockmyschema.schema.parser import SchemaParser, SchemaValidationError
from mockmyschema.schema.models import SchemaDef, TableDef, ColumnDef


class TestSchemaParser:
    """Test suite for SchemaParser."""
    
    def test_parse_valid_simple_schema(self):
        """Test parsing a simple valid schema."""
        schema_dict = {
            "version": "1.0",
            "tables": {
                "users": {
                    "rows": 1000,
                    "columns": {
                        "id": {
                            "type": "sequence",
                            "primary_key": True
                        },
                        "name": {
                            "type": "string",
                            "max_length": 50
                        }
                    }
                }
            }
        }
        
        parser = SchemaParser()
        schema = parser.parse_dict(schema_dict)
        
        assert isinstance(schema, SchemaDef)
        assert schema.version == "1.0"
        assert len(schema.tables) == 1
        assert "users" in schema.tables
        
        users_table = schema.tables["users"]
        assert isinstance(users_table, TableDef)
        assert users_table.rows == 1000
        assert len(users_table.columns) == 2
        
        id_col = users_table.columns["id"]
        assert id_col.type == "sequence"
        assert id_col.primary_key is True
        
        name_col = users_table.columns["name"]
        assert name_col.type == "string"
        assert name_col.max_length == 50
    
    def test_parse_schema_with_references(self):
        """Test parsing schema with foreign key references."""
        schema_dict = {
            "version": "1.0",
            "tables": {
                "users": {
                    "rows": 100,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True},
                        "name": {"type": "string"}
                    }
                },
                "posts": {
                    "rows": 500,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True},
                        "user_id": {"type": "ref", "table": "users", "column": "id"},
                        "title": {"type": "string"}
                    }
                }
            }
        }
        
        parser = SchemaParser()
        schema = parser.parse_dict(schema_dict)
        
        posts_table = schema.tables["posts"]
        user_id_col = posts_table.columns["user_id"]
        
        assert user_id_col.type == "ref"
        assert user_id_col.table == "users"
        assert user_id_col.column == "id"
    
    def test_parse_schema_with_enums(self):
        """Test parsing schema with enum types."""
        schema_dict = {
            "version": "1.0",
            "tables": {
                "products": {
                    "rows": 100,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True},
                        "category": {
                            "type": "enum",
                            "values": ["electronics", "books", "clothing"],
                            "weights": [40, 30, 30]
                        }
                    }
                }
            }
        }
        
        parser = SchemaParser()
        schema = parser.parse_dict(schema_dict)
        
        category_col = schema.tables["products"].columns["category"]
        assert category_col.type == "enum"
        assert category_col.values == ["electronics", "books", "clothing"]
        assert category_col.weights == [40, 30, 30]
    
    def test_parse_schema_with_temporal_types(self):
        """Test parsing schema with datetime/date types."""
        schema_dict = {
            "version": "1.0",
            "tables": {
                "events": {
                    "rows": 100,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True},
                        "created_at": {
                            "type": "datetime",
                            "start": "2023-01-01",
                            "end": "2024-12-31"
                        },
                        "birth_date": {
                            "type": "date",
                            "start": "1950-01-01",
                            "end": "2005-12-31"
                        }
                    }
                }
            }
        }
        
        parser = SchemaParser()
        schema = parser.parse_dict(schema_dict)
        
        created_at_col = schema.tables["events"].columns["created_at"]
        assert created_at_col.type == "datetime"
        assert created_at_col.start == "2023-01-01"
        assert created_at_col.end == "2024-12-31"
        
        birth_date_col = schema.tables["events"].columns["birth_date"]
        assert birth_date_col.type == "date"
    
    def test_missing_version_fails(self):
        """Test that missing version causes validation error."""
        schema_dict = {
            "tables": {
                "users": {
                    "rows": 100,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True}
                    }
                }
            }
        }
        
        parser = SchemaParser()
        with pytest.raises(SchemaValidationError, match="missing required field: version"):
            parser.parse_dict(schema_dict)
    
    def test_missing_tables_fails(self):
        """Test that missing tables causes validation error."""
        schema_dict = {"version": "1.0"}
        
        parser = SchemaParser()
        with pytest.raises(SchemaValidationError, match="missing required field: tables"):
            parser.parse_dict(schema_dict)
    
    def test_missing_rows_fails(self):
        """Test that missing rows in table causes validation error."""
        schema_dict = {
            "version": "1.0",
            "tables": {
                "users": {
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True}
                    }
                }
            }
        }
        
        parser = SchemaParser()
        with pytest.raises(SchemaValidationError, match="missing required field: rows"):
            parser.parse_dict(schema_dict)
    
    def test_invalid_column_type_fails(self):
        """Test that invalid column type causes validation error."""
        schema_dict = {
            "version": "1.0",
            "tables": {
                "users": {
                    "rows": 100,
                    "columns": {
                        "id": {"type": "invalid_type", "primary_key": True}
                    }
                }
            }
        }
        
        parser = SchemaParser()
        with pytest.raises(SchemaValidationError, match="unsupported type 'invalid_type'"):
            parser.parse_dict(schema_dict)
    
    def test_invalid_reference_table_fails(self):
        """Test that reference to non-existent table fails."""
        schema_dict = {
            "version": "1.0",
            "tables": {
                "posts": {
                    "rows": 100,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True},
                        "user_id": {"type": "ref", "table": "users", "column": "id"}
                    }
                }
            }
        }
        
        parser = SchemaParser()
        with pytest.raises(SchemaValidationError, match="references unknown table 'users'"):
            parser.parse_dict(schema_dict)
    
    def test_invalid_reference_column_fails(self):
        """Test that reference to non-existent column fails."""
        schema_dict = {
            "version": "1.0",
            "tables": {
                "users": {
                    "rows": 100,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True}
                    }
                },
                "posts": {
                    "rows": 100,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True},
                        "user_id": {"type": "ref", "table": "users", "column": "name"}
                    }
                }
            }
        }
        
        parser = SchemaParser()
        with pytest.raises(SchemaValidationError, match="references unknown column 'users.name'"):
            parser.parse_dict(schema_dict)
    
    def test_enum_without_values_fails(self):
        """Test that enum without values fails."""
        schema_dict = {
            "version": "1.0",
            "tables": {
                "products": {
                    "rows": 100,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True},
                        "category": {"type": "enum"}
                    }
                }
            }
        }
        
        parser = SchemaParser()
        with pytest.raises(SchemaValidationError, match="enum type requires 'values'"):
            parser.parse_dict(schema_dict)
    
    def test_ref_without_table_fails(self):
        """Test that ref without table fails."""
        schema_dict = {
            "version": "1.0",
            "tables": {
                "posts": {
                    "rows": 100,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True},
                        "user_id": {"type": "ref", "column": "id"}
                    }
                }
            }
        }
        
        parser = SchemaParser()
        with pytest.raises(SchemaValidationError, match="ref type requires 'table' and 'column'"):
            parser.parse_dict(schema_dict)
    
    def test_no_primary_key_fails(self):
        """Test that table without primary key fails."""
        schema_dict = {
            "version": "1.0",
            "tables": {
                "users": {
                    "rows": 100,
                    "columns": {
                        "name": {"type": "string"}
                    }
                }
            }
        }
        
        parser = SchemaParser()
        with pytest.raises(SchemaValidationError, match="must have at least one primary key column"):
            parser.parse_dict(schema_dict)
    
    def test_locale_parsing(self):
        """Test locale parsing and defaults."""
        schema_dict = {
            "version": "1.0",
            "locale": "en_IN",
            "tables": {
                "users": {
                    "rows": 100,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True}
                    }
                }
            }
        }
        
        parser = SchemaParser()
        schema = parser.parse_dict(schema_dict)
        
        assert schema.locale == "en_IN"
    
    def test_default_locale(self):
        """Test default locale when not specified."""
        schema_dict = {
            "version": "1.0",
            "tables": {
                "users": {
                    "rows": 100,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True}
                    }
                }
            }
        }
        
        parser = SchemaParser()
        schema = parser.parse_dict(schema_dict)
        
        assert schema.locale == "en_US"