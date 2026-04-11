"""Command-line interface for MockMySchema."""

import sys
import time
from pathlib import Path
from typing import Optional

import click
import yaml

from .schema.parser import SchemaParser, SchemaValidationError
from .generators.engine import GenerationEngine
from .__init__ import __version__


@click.group()
@click.version_option(version=__version__, prog_name="MockMySchema")
def main():
    """MockMySchema - Generate realistic mock data from YAML schema definitions.
    
    A powerful Python CLI tool that reads YAML schema definitions and generates
    realistic CSV data with proper foreign key relationships, unique constraints,
    and statistical distributions.
    """
    pass


@main.command()
@click.argument('schema_file', type=click.Path(exists=True, path_type=Path))
@click.option('-o', '--output', 'output_dir', type=click.Path(path_type=Path),
              default='./output', help='Output directory for generated CSV files')
@click.option('--seed', type=int, help='Random seed for reproducible generation')
@click.option('--chunk-size', type=int, help='Chunk size for memory-efficient generation')
@click.option('--compress', is_flag=True, help='Compress output files with gzip')
@click.option('--quiet', is_flag=True, help='Suppress progress output')
@click.option('--validate-only', is_flag=True, help='Only validate schema without generating data')
@click.option('--stats', is_flag=True, help='Show generation statistics')
@click.option('--format', 'output_format', type=click.Choice(['csv', 'sql', 'both']),
              default='csv', help='Output format: csv, sql (INSERT statements), or both')
def generate(schema_file: Path, output_dir: Path, seed: Optional[int],
            chunk_size: Optional[int], compress: bool, quiet: bool,
            validate_only: bool, stats: bool, output_format: str):
    """Generate mock data from a YAML schema file.
    
    SCHEMA_FILE: Path to the YAML schema definition file
    
    Example:
        mockmyschema generate schema.yaml -o ./data --seed 42
    """
    verbose = not quiet
    
    if verbose:
        click.echo(f"🎯 MockMySchema v{__version__}")
        click.echo(f"📄 Schema file: {schema_file}")
        click.echo()
    
    # Parse and validate schema
    parser = SchemaParser()
    
    try:
        if verbose:
            click.echo("📋 Parsing schema...")
        
        schema = parser.parse_file(schema_file)
        
        if verbose:
            click.echo("✅ Schema validation passed")
            click.echo(f"   Tables: {len(schema.tables)}")
            click.echo(f"   Locale: {schema.locale}")
            click.echo(f"   Version: {schema.version}")
            click.echo()
        
        # If validate-only flag is set, stop here
        if validate_only:
            click.echo("✅ Schema is valid!")
            return
        
        # Override chunk size if provided
        if chunk_size:
            for table in schema.tables.values():
                table.chunk_size = chunk_size
        
        # Initialize generation engine
        engine = GenerationEngine(
            schema=schema,
            output_dir=output_dir,
            seed=seed,
            verbose=verbose,
            output_format=output_format
        )
        
        # Set compression if requested
        if compress:
            engine.writer.compress = True
        
        # Generate data
        start_time = time.time()
        
        output_files = engine.generate_all()
        
        end_time = time.time()
        generation_time = end_time - start_time
        
        # Show results
        if verbose:
            click.echo()
            click.echo(f"⏱️  Generation completed in {generation_time:.2f} seconds")
            
            # Show output files
            click.echo("📁 Generated files:")
            for table_name, file_path in output_files.items():
                file_size = Path(file_path).stat().st_size
                click.echo(f"   {table_name}: {file_path} ({file_size:,} bytes)")
            
            # Show generation statistics if requested
            if stats:
                click.echo()
                click.echo("📊 Generation Statistics:")
                gen_stats = engine.get_generation_stats()
                click.echo(f"   Total tables: {gen_stats['total_tables']}")
                click.echo(f"   Total rows: {gen_stats['total_rows']:,}")
                click.echo(f"   Total columns: {gen_stats['total_columns']}")
                click.echo(f"   Generation order: {' → '.join(gen_stats['generation_order'])}")
                
                # Validate output
                validation = engine.validate_output(output_files)
                click.echo()
                click.echo("🔍 Output Validation:")
                for table_name, result in validation.items():
                    status = "✅" if result['exists'] else "❌"
                    click.echo(f"   {status} {table_name}: {result['size_bytes']:,} bytes")
        else:
            # Quiet mode - just show summary
            total_rows = sum(table.rows for table in schema.tables.values())
            click.echo(f"Generated {len(output_files)} tables, {total_rows:,} total rows in {generation_time:.2f}s")
        
    except SchemaValidationError as e:
        click.echo(f"❌ Schema validation failed: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"❌ Generation failed: {e}", err=True)
        if verbose:
            import traceback
            click.echo(traceback.format_exc(), err=True)
        sys.exit(1)


@main.command()
@click.argument('schema_file', type=click.Path(exists=True, path_type=Path))
def validate(schema_file: Path):
    """Validate a YAML schema file without generating data.
    
    SCHEMA_FILE: Path to the YAML schema definition file
    """
    click.echo(f"🔍 Validating schema: {schema_file}")
    
    parser = SchemaParser()
    
    try:
        schema = parser.parse_file(schema_file)
        
        click.echo("✅ Schema validation passed!")
        click.echo(f"   Version: {schema.version}")
        click.echo(f"   Locale: {schema.locale}")
        click.echo(f"   Tables: {len(schema.tables)}")
        
        # Show table details
        for table_name, table_def in schema.tables.items():
            click.echo(f"   📊 {table_name}: {table_def.rows:,} rows, {len(table_def.columns)} columns")
            
            # Show foreign keys
            fk_cols = table_def.get_foreign_key_columns()
            if fk_cols:
                for fk in fk_cols:
                    click.echo(f"      🔗 {fk.name} → {fk.table}.{fk.column}")
            
            # Show unique columns
            unique_cols = table_def.get_unique_columns()
            if unique_cols:
                unique_names = [col.name for col in unique_cols]
                click.echo(f"      🔐 Unique: {', '.join(unique_names)}")
        
        # Validate dependencies
        from .schema.resolver import DependencyResolver
        resolver = DependencyResolver(schema)
        
        try:
            resolver.validate_no_self_references()
            generation_order = resolver.get_generation_order()
            click.echo(f"   📈 Generation order: {' → '.join(generation_order)}")
            
        except Exception as dep_error:
            click.echo(f"⚠️  Dependency warning: {dep_error}")
        
    except SchemaValidationError as e:
        click.echo(f"❌ Schema validation failed: {e}")
        sys.exit(1)
    except Exception as e:
        click.echo(f"❌ Validation error: {e}")
        sys.exit(1)


@main.command()
@click.argument('template_name', type=click.Choice(['ecommerce', 'banking', 'saas', 'simple']))
@click.option('-o', '--output', 'output_file', type=click.Path(path_type=Path),
              help='Output file path (default: template_name.yaml)')
def create_template(template_name: str, output_file: Optional[Path]):
    """Create a schema template file.
    
    TEMPLATE_NAME: Name of the template to create (ecommerce, banking, saas, simple)
    """
    if not output_file:
        output_file = Path(f"{template_name}.yaml")
    
    templates = {
        "simple": _get_simple_template(),
        "ecommerce": _get_ecommerce_template(),
        "banking": _get_banking_template(),
        "saas": _get_saas_template(),
    }
    
    template_content = templates[template_name]
    
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(template_content)
        
        click.echo(f"✅ Created {template_name} template: {output_file}")
        click.echo(f"📝 Edit the file and run: mockmyschema generate {output_file}")
        
    except Exception as e:
        click.echo(f"❌ Failed to create template: {e}")
        sys.exit(1)


@main.command()
def info():
    """Show information about MockMySchema."""
    click.echo(f"MockMySchema v{__version__}")
    click.echo()
    click.echo("📖 Documentation: https://github.com/radha9887/mockmyschema")
    click.echo("🐛 Issues: https://github.com/radha9887/mockmyschema/issues")
    click.echo()
    click.echo("Supported column types:")
    
    types_info = {
        "Primitive": ["sequence", "uuid", "int", "float", "decimal", "string", "bool", "enum"],
        "Semantic": ["name", "email", "phone", "address", "city", "company", "text"],
        "Temporal": ["datetime", "date"],
        "Reference": ["ref"]
    }
    
    for category, types in types_info.items():
        click.echo(f"  {category}: {', '.join(types)}")
    
    click.echo()
    click.echo("Supported distributions:")
    click.echo("  uniform, normal, lognormal, zipf, exponential, beta, pareto")


def _get_simple_template() -> str:
    """Get simple template content."""
    return '''version: "1.0"
locale: en_US

tables:
  users:
    rows: 1000
    columns:
      id:
        type: sequence
        primary_key: true
      name:
        type: name
      email:
        type: email
        unique: true
      age:
        type: int
        min_value: 18
        max_value: 80
        distribution: normal
      created_at:
        type: datetime
        start: "2023-01-01"
        end: "2024-12-31"

  posts:
    rows: 5000
    columns:
      id:
        type: sequence
        primary_key: true
      user_id:
        type: ref
        table: users
        column: id
        distribution: zipf
      title:
        type: string
        min_length: 10
        max_length: 100
      content:
        type: text
      published_at:
        type: datetime
        after: users.created_at
        end: "2024-12-31"
'''

def _get_ecommerce_template() -> str:
    """Get ecommerce template content."""
    return '''version: "1.0"
locale: en_US

tables:
  customers:
    rows: 100_000
    columns:
      customer_id:
        type: uuid
        primary_key: true
      first_name:
        type: first_name
      last_name:
        type: last_name
      email:
        type: email
        unique: true
      phone:
        type: phone
      address:
        type: address
      city:
        type: city
      country:
        type: country
      tier:
        type: enum
        values: [bronze, silver, gold, platinum]
        weights: [50, 30, 15, 5]
      signup_date:
        type: datetime
        start: "2020-01-01"
        end: "2024-12-31"

  products:
    rows: 10_000
    columns:
      product_id:
        type: sequence
        primary_key: true
      name:
        type: string
        min_length: 5
        max_length: 50
      category:
        type: enum
        values: [electronics, clothing, books, home, sports]
        weights: [25, 25, 20, 20, 10]
      price:
        type: decimal
        min_value: 5.99
        max_value: 999.99
        precision: 10
        scale: 2
        distribution: lognormal
      stock_quantity:
        type: int
        min_value: 0
        max_value: 1000
        distribution: exponential

  orders:
    rows: 500_000
    columns:
      order_id:
        type: sequence
        primary_key: true
      customer_id:
        type: ref
        table: customers
        column: customer_id
        distribution: zipf
      order_date:
        type: datetime
        after: customers.signup_date
        end: "2024-12-31"
      status:
        type: enum
        values: [pending, processing, shipped, delivered, cancelled]
        weights: [5, 10, 25, 55, 5]
      total:
        type: decimal
        min_value: 10.00
        max_value: 5000.00
        precision: 10
        scale: 2
        distribution: lognormal

  order_items:
    rows: 1_500_000
    columns:
      item_id:
        type: sequence
        primary_key: true
      order_id:
        type: ref
        table: orders
        column: order_id
        distribution: zipf
      product_id:
        type: ref
        table: products
        column: product_id
        distribution: zipf
      quantity:
        type: int
        min_value: 1
        max_value: 10
        distribution: exponential
      unit_price:
        type: decimal
        min_value: 5.99
        max_value: 999.99
        precision: 10
        scale: 2
'''

def _get_banking_template() -> str:
    """Get banking template content."""
    return '''version: "1.0"
locale: en_US

tables:
  customers:
    rows: 50_000
    columns:
      customer_id:
        type: uuid
        primary_key: true
      first_name:
        type: first_name
      last_name:
        type: last_name
      email:
        type: email
        unique: true
      phone:
        type: phone
      ssn:
        type: ssn
        unique: true
      date_of_birth:
        type: date
        start: "1950-01-01"
        end: "2005-12-31"
        distribution: normal
      address:
        type: address
      city:
        type: city
      account_opened:
        type: datetime
        start: "2010-01-01"
        end: "2024-12-31"

  accounts:
    rows: 75_000
    columns:
      account_id:
        type: sequence
        primary_key: true
      customer_id:
        type: ref
        table: customers
        column: customer_id
        distribution: zipf
      account_type:
        type: enum
        values: [checking, savings, credit, loan]
        weights: [40, 35, 20, 5]
      balance:
        type: decimal
        min_value: -5000.00
        max_value: 100000.00
        precision: 15
        scale: 2
        distribution: lognormal
      opened_date:
        type: datetime
        after: customers.account_opened
        end: "2024-12-31"

  transactions:
    rows: 2_000_000
    columns:
      transaction_id:
        type: uuid
        primary_key: true
      account_id:
        type: ref
        table: accounts
        column: account_id
        distribution: zipf
      transaction_type:
        type: enum
        values: [deposit, withdrawal, transfer, fee, interest]
        weights: [30, 25, 25, 15, 5]
      amount:
        type: decimal
        min_value: -10000.00
        max_value: 10000.00
        precision: 15
        scale: 2
        distribution: lognormal
      description:
        type: string
        min_length: 10
        max_length: 100
      transaction_date:
        type: datetime
        after: accounts.opened_date
        end: "2024-12-31"
'''

def _get_saas_template() -> str:
    """Get SaaS template content."""
    return '''version: "1.0"
locale: en_US

tables:
  organizations:
    rows: 5_000
    columns:
      org_id:
        type: uuid
        primary_key: true
      name:
        type: company
      domain:
        type: domain
        unique: true
      plan:
        type: enum
        values: [starter, professional, enterprise]
        weights: [60, 30, 10]
      created_at:
        type: datetime
        start: "2020-01-01"
        end: "2024-12-31"

  users:
    rows: 50_000
    columns:
      user_id:
        type: uuid
        primary_key: true
      org_id:
        type: ref
        table: organizations
        column: org_id
        distribution: zipf
      email:
        type: email
        unique: true
      first_name:
        type: first_name
      last_name:
        type: last_name
      role:
        type: enum
        values: [admin, editor, viewer, guest]
        weights: [5, 20, 60, 15]
      is_active:
        type: bool
        true_pct: 0.85
      joined_at:
        type: datetime
        after: organizations.created_at
        end: "2024-12-31"

  projects:
    rows: 25_000
    columns:
      project_id:
        type: uuid
        primary_key: true
      org_id:
        type: ref
        table: organizations
        column: org_id
        distribution: uniform
      name:
        type: string
        min_length: 5
        max_length: 50
      description:
        type: text
      status:
        type: enum
        values: [active, archived, deleted]
        weights: [70, 25, 5]
      created_at:
        type: datetime
        after: organizations.created_at
        end: "2024-12-31"

  activities:
    rows: 1_000_000
    columns:
      activity_id:
        type: sequence
        primary_key: true
      user_id:
        type: ref
        table: users
        column: user_id
        distribution: zipf
      project_id:
        type: ref
        table: projects
        column: project_id
        distribution: zipf
      action:
        type: enum
        values: [view, edit, create, delete, share, comment]
        weights: [40, 25, 15, 5, 10, 5]
      timestamp:
        type: datetime
        after: users.joined_at
        end: "2024-12-31"
'''


if __name__ == "__main__":
    main()