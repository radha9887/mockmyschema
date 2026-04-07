# MockMySchema Examples

This directory contains example schema files that demonstrate various features and use cases.

## Example Schemas

### simple.yaml
A basic example with users and posts demonstrating:
- Sequential IDs
- Foreign key relationships
- Basic data types (int, string, datetime)
- Temporal constraints (after)
- Distribution types (normal, zipf)

Generate with:
```bash
mockmyschema generate simple.yaml -o ./simple_output/
```

### ecommerce.yaml
An e-commerce example demonstrating:
- UUID primary keys
- Multiple foreign key relationships
- Enum types with weights
- Decimal types for prices
- Complex temporal relationships
- Various distributions (lognormal, exponential, zipf)

Generate with:
```bash
mockmyschema generate ecommerce.yaml -o ./ecommerce_output/
```

## Usage

1. Copy an example file to your working directory
2. Modify the schema to fit your needs
3. Run the generation command
4. Find your generated CSV files in the output directory

## Schema Customization

You can modify these examples by:
- Changing row counts for different data volumes
- Adjusting distributions for more realistic patterns
- Adding new columns or tables
- Modifying locale for different regions
- Adjusting chunk sizes for memory management

## Template Generation

You can also generate templates using the CLI:

```bash
# Create new schema templates
mockmyschema create-template simple -o my_schema.yaml
mockmyschema create-template ecommerce -o my_ecommerce.yaml
mockmyschema create-template banking -o my_banking.yaml
mockmyschema create-template saas -o my_saas.yaml
```