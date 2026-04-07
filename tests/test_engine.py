"""Tests for generation engine."""

import pytest
import tempfile
import shutil
from pathlib import Path

from mockmyschema.schema.parser import SchemaParser
from mockmyschema.generators.engine import GenerationEngine


class TestGenerationEngine:
    """Test suite for GenerationEngine."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.temp_dir = Path(tempfile.mkdtemp())
        
    def teardown_method(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_simple_generation(self):
        """Test generation of a simple schema."""
        schema_dict = {
            "version": "1.0",
            "tables": {
                "users": {
                    "rows": 100,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True},
                        "name": {"type": "string", "max_length": 20},
                        "age": {"type": "int", "min_value": 18, "max_value": 65}
                    }
                }
            }
        }
        
        parser = SchemaParser()
        schema = parser.parse_dict(schema_dict)
        
        engine = GenerationEngine(
            schema=schema,
            output_dir=self.temp_dir,
            seed=42,
            verbose=False
        )
        
        output_files = engine.generate_all()
        
        assert len(output_files) == 1
        assert "users" in output_files
        
        # Check that file was created
        users_file = Path(output_files["users"])
        assert users_file.exists()
        assert users_file.stat().st_size > 0
        
        # Verify content structure
        with open(users_file, 'r') as f:
            lines = f.readlines()
            assert len(lines) == 101  # Header + 100 rows
            
            # Check header
            header = lines[0].strip()
            assert "id" in header
            assert "name" in header
            assert "age" in header
    
    def test_foreign_key_generation(self):
        """Test generation with foreign key relationships."""
        schema_dict = {
            "version": "1.0",
            "tables": {
                "users": {
                    "rows": 10,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True},
                        "name": {"type": "string"}
                    }
                },
                "posts": {
                    "rows": 30,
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
        
        engine = GenerationEngine(
            schema=schema,
            output_dir=self.temp_dir,
            seed=42,
            verbose=False
        )
        
        output_files = engine.generate_all()
        
        assert len(output_files) == 2
        assert "users" in output_files
        assert "posts" in output_files
        
        # Check both files exist
        for file_path in output_files.values():
            assert Path(file_path).exists()
            assert Path(file_path).stat().st_size > 0
    
    def test_enum_generation(self):
        """Test generation with enum types."""
        schema_dict = {
            "version": "1.0",
            "tables": {
                "products": {
                    "rows": 50,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True},
                        "category": {
                            "type": "enum",
                            "values": ["A", "B", "C"],
                            "weights": [50, 30, 20]
                        }
                    }
                }
            }
        }
        
        parser = SchemaParser()
        schema = parser.parse_dict(schema_dict)
        
        engine = GenerationEngine(
            schema=schema,
            output_dir=self.temp_dir,
            seed=42,
            verbose=False
        )
        
        output_files = engine.generate_all()
        
        assert "products" in output_files
        products_file = Path(output_files["products"])
        assert products_file.exists()
        
        # Verify enum values are correct
        with open(products_file, 'r') as f:
            content = f.read()
            assert "A" in content
            assert "B" in content
            assert "C" in content
    
    def test_semantic_types(self):
        """Test generation with semantic types."""
        schema_dict = {
            "version": "1.0",
            "tables": {
                "contacts": {
                    "rows": 20,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True},
                        "name": {"type": "name"},
                        "email": {"type": "email", "unique": True},
                        "phone": {"type": "phone"}
                    }
                }
            }
        }
        
        parser = SchemaParser()
        schema = parser.parse_dict(schema_dict)
        
        engine = GenerationEngine(
            schema=schema,
            output_dir=self.temp_dir,
            seed=42,
            verbose=False
        )
        
        output_files = engine.generate_all()
        
        assert "contacts" in output_files
        contacts_file = Path(output_files["contacts"])
        assert contacts_file.exists()
        
        # Verify email format
        with open(contacts_file, 'r') as f:
            lines = f.readlines()
            # Check a few lines for email format
            for line in lines[1:6]:  # Skip header, check first 5 rows
                parts = line.strip().split(',')
                if len(parts) >= 3:
                    email = parts[2].strip('"')
                    if email:  # Skip empty cells
                        assert '@' in email
    
    def test_datetime_generation(self):
        """Test generation with datetime types."""
        schema_dict = {
            "version": "1.0",
            "tables": {
                "events": {
                    "rows": 20,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True},
                        "created_at": {
                            "type": "datetime",
                            "start": "2023-01-01",
                            "end": "2023-12-31"
                        },
                        "date_only": {
                            "type": "date",
                            "start": "2023-01-01",
                            "end": "2023-12-31"
                        }
                    }
                }
            }
        }
        
        parser = SchemaParser()
        schema = parser.parse_dict(schema_dict)
        
        engine = GenerationEngine(
            schema=schema,
            output_dir=self.temp_dir,
            seed=42,
            verbose=False
        )
        
        output_files = engine.generate_all()
        
        assert "events" in output_files
        events_file = Path(output_files["events"])
        assert events_file.exists()
        
        # Verify datetime format (ISO format expected)
        with open(events_file, 'r') as f:
            lines = f.readlines()
            # Check first data row
            if len(lines) > 1:
                parts = lines[1].strip().split(',')
                if len(parts) >= 3:
                    datetime_val = parts[1].strip('"')
                    if datetime_val:
                        assert '2023' in datetime_val
                        assert 'T' in datetime_val or '-' in datetime_val
    
    def test_chunked_generation(self):
        """Test chunked generation for memory efficiency."""
        schema_dict = {
            "version": "1.0",
            "tables": {
                "large_table": {
                    "rows": 1000,
                    "chunk_size": 250,  # Force chunking
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True},
                        "value": {"type": "int", "min_value": 1, "max_value": 100}
                    }
                }
            }
        }
        
        parser = SchemaParser()
        schema = parser.parse_dict(schema_dict)
        
        engine = GenerationEngine(
            schema=schema,
            output_dir=self.temp_dir,
            seed=42,
            verbose=False
        )
        
        output_files = engine.generate_all()
        
        assert "large_table" in output_files
        large_file = Path(output_files["large_table"])
        assert large_file.exists()
        
        # Should have header + 1000 rows
        with open(large_file, 'r') as f:
            lines = f.readlines()
            assert len(lines) == 1001
    
    def test_generation_stats(self):
        """Test generation statistics."""
        schema_dict = {
            "version": "1.0",
            "locale": "en_US",
            "tables": {
                "table1": {
                    "rows": 100,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True},
                        "name": {"type": "string"}
                    }
                },
                "table2": {
                    "rows": 200,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True},
                        "value": {"type": "int"}
                    }
                }
            }
        }
        
        parser = SchemaParser()
        schema = parser.parse_dict(schema_dict)
        
        engine = GenerationEngine(
            schema=schema,
            output_dir=self.temp_dir,
            seed=42,
            verbose=False
        )
        
        stats = engine.get_generation_stats()
        
        assert stats["total_tables"] == 2
        assert stats["total_rows"] == 300
        assert stats["total_columns"] == 4
        assert stats["schema_version"] == "1.0"
        assert stats["locale"] == "en_US"
        assert "table_stats" in stats
        assert "generation_order" in stats
    
    def test_output_validation(self):
        """Test output file validation."""
        schema_dict = {
            "version": "1.0",
            "tables": {
                "test_table": {
                    "rows": 50,
                    "columns": {
                        "id": {"type": "sequence", "primary_key": True}
                    }
                }
            }
        }
        
        parser = SchemaParser()
        schema = parser.parse_dict(schema_dict)
        
        engine = GenerationEngine(
            schema=schema,
            output_dir=self.temp_dir,
            seed=42,
            verbose=False
        )
        
        output_files = engine.generate_all()
        validation = engine.validate_output(output_files)
        
        assert "test_table" in validation
        result = validation["test_table"]
        assert result["exists"] is True
        assert result["size_bytes"] > 0
        assert result["estimated_rows"] > 0