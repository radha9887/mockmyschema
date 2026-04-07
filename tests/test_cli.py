"""Tests for CLI interface."""

import pytest
import tempfile
import shutil
from pathlib import Path
from click.testing import CliRunner

from mockmyschema.cli import main


class TestCLI:
    """Test suite for CLI interface."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.temp_dir = Path(tempfile.mkdtemp())
        self.runner = CliRunner()
        
    def teardown_method(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def create_test_schema(self, filename="test_schema.yaml"):
        """Create a test schema file."""
        schema_content = '''version: "1.0"
locale: en_US

tables:
  users:
    rows: 100
    columns:
      id:
        type: sequence
        primary_key: true
      name:
        type: string
        max_length: 50
      email:
        type: email
        unique: true
      age:
        type: int
        min_value: 18
        max_value: 65

  posts:
    rows: 300
    columns:
      id:
        type: sequence
        primary_key: true
      user_id:
        type: ref
        table: users
        column: id
      title:
        type: string
        min_length: 10
        max_length: 100
      created_at:
        type: datetime
        start: "2023-01-01"
        end: "2023-12-31"
'''
        
        schema_file = self.temp_dir / filename
        with open(schema_file, 'w') as f:
            f.write(schema_content)
        return schema_file
    
    def test_generate_command(self):
        """Test the generate command."""
        schema_file = self.create_test_schema()
        output_dir = self.temp_dir / "output"
        
        result = self.runner.invoke(main, [
            'generate',
            str(schema_file),
            '-o', str(output_dir),
            '--quiet',
            '--seed', '42'
        ])
        
        assert result.exit_code == 0
        
        # Check output files were created
        users_file = output_dir / "users.csv"
        posts_file = output_dir / "posts.csv"
        
        assert users_file.exists()
        assert posts_file.exists()
        assert users_file.stat().st_size > 0
        assert posts_file.stat().st_size > 0
    
    def test_validate_command(self):
        """Test the validate command."""
        schema_file = self.create_test_schema()
        
        result = self.runner.invoke(main, [
            'validate',
            str(schema_file)
        ])
        
        assert result.exit_code == 0
        assert "Schema validation passed!" in result.output
        assert "users: 100 rows" in result.output
        assert "posts: 300 rows" in result.output
    
    def test_validate_invalid_schema(self):
        """Test validation of invalid schema."""
        schema_content = '''version: "1.0"
tables:
  users:
    rows: 100
    columns:
      name:
        type: string
        # Missing primary key
'''
        
        schema_file = self.temp_dir / "invalid_schema.yaml"
        with open(schema_file, 'w') as f:
            f.write(schema_content)
        
        result = self.runner.invoke(main, [
            'validate',
            str(schema_file)
        ])
        
        assert result.exit_code == 1
        assert "Schema validation failed" in result.output
    
    def test_validate_only_flag(self):
        """Test the validate-only flag in generate command."""
        schema_file = self.create_test_schema()
        
        result = self.runner.invoke(main, [
            'generate',
            str(schema_file),
            '--validate-only'
        ])
        
        assert result.exit_code == 0
        assert "Schema is valid!" in result.output
        
        # Should not create output files
        output_dir = Path('./output')
        if output_dir.exists():
            assert not list(output_dir.glob("*.csv"))
    
    def test_create_template_simple(self):
        """Test creating simple template."""
        template_file = self.temp_dir / "simple_template.yaml"
        
        result = self.runner.invoke(main, [
            'create-template',
            'simple',
            '-o', str(template_file)
        ])
        
        assert result.exit_code == 0
        assert template_file.exists()
        assert "Created simple template" in result.output
        
        # Verify template content
        with open(template_file, 'r') as f:
            content = f.read()
            assert 'version: "1.0"' in content
            assert 'users:' in content
            assert 'posts:' in content
    
    def test_create_template_ecommerce(self):
        """Test creating ecommerce template."""
        template_file = self.temp_dir / "ecommerce_template.yaml"
        
        result = self.runner.invoke(main, [
            'create-template',
            'ecommerce',
            '-o', str(template_file)
        ])
        
        assert result.exit_code == 0
        assert template_file.exists()
        
        with open(template_file, 'r') as f:
            content = f.read()
            assert 'customers:' in content
            assert 'products:' in content
            assert 'orders:' in content
    
    def test_info_command(self):
        """Test the info command."""
        result = self.runner.invoke(main, ['info'])
        
        assert result.exit_code == 0
        assert "MockMySchema" in result.output
        assert "Supported column types:" in result.output
        assert "Supported distributions:" in result.output
        assert "uniform" in result.output
        assert "sequence" in result.output
    
    def test_version_option(self):
        """Test the version option."""
        result = self.runner.invoke(main, ['--version'])
        
        assert result.exit_code == 0
        assert "MockMySchema" in result.output
    
    def test_help_option(self):
        """Test the help option."""
        result = self.runner.invoke(main, ['--help'])
        
        assert result.exit_code == 0
        assert "MockMySchema" in result.output
        assert "generate" in result.output
        assert "validate" in result.output
    
    def test_generate_with_stats(self):
        """Test generate command with stats flag."""
        schema_file = self.create_test_schema()
        output_dir = self.temp_dir / "stats_output"
        
        result = self.runner.invoke(main, [
            'generate',
            str(schema_file),
            '-o', str(output_dir),
            '--stats',
            '--seed', '42'
        ])
        
        assert result.exit_code == 0
        assert "Generation Statistics:" in result.output
        assert "Total tables:" in result.output
        assert "Total rows:" in result.output
        assert "Generation order:" in result.output
        assert "Output Validation:" in result.output
    
    def test_generate_with_compression(self):
        """Test generate command with compression."""
        schema_file = self.create_test_schema()
        output_dir = self.temp_dir / "compressed_output"
        
        result = self.runner.invoke(main, [
            'generate',
            str(schema_file),
            '-o', str(output_dir),
            '--compress',
            '--quiet',
            '--seed', '42'
        ])
        
        assert result.exit_code == 0
        
        # Check that .gz files were created
        users_file = output_dir / "users.csv.gz"
        posts_file = output_dir / "posts.csv.gz"
        
        assert users_file.exists()
        assert posts_file.exists()
    
    def test_generate_with_chunk_size(self):
        """Test generate command with custom chunk size."""
        schema_file = self.create_test_schema()
        output_dir = self.temp_dir / "chunked_output"
        
        result = self.runner.invoke(main, [
            'generate',
            str(schema_file),
            '-o', str(output_dir),
            '--chunk-size', '50',
            '--quiet',
            '--seed', '42'
        ])
        
        assert result.exit_code == 0
        
        # Files should still be created successfully
        users_file = output_dir / "users.csv"
        posts_file = output_dir / "posts.csv"
        
        assert users_file.exists()
        assert posts_file.exists()
    
    def test_generate_nonexistent_file(self):
        """Test generate with non-existent schema file."""
        result = self.runner.invoke(main, [
            'generate',
            'nonexistent_file.yaml'
        ])
        
        assert result.exit_code == 2  # Click's error for missing file
        assert "does not exist" in result.output.lower()
    
    def test_generate_invalid_yaml(self):
        """Test generate with invalid YAML file."""
        invalid_file = self.temp_dir / "invalid.yaml"
        with open(invalid_file, 'w') as f:
            f.write("invalid: yaml: content: [unclosed")
        
        result = self.runner.invoke(main, [
            'generate',
            str(invalid_file)
        ])
        
        assert result.exit_code == 1
        assert "Schema validation failed" in result.output