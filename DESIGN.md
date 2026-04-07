# MockMySchema Architecture & Design

This document provides a comprehensive overview of MockMySchema's architecture, design decisions, and implementation details.

## 📐 System Overview

MockMySchema follows a modular, pipeline-based architecture that transforms YAML schema definitions into realistic datasets through a series of well-defined stages:

```
┌─────────────┐    ┌──────────────┐    ┌─────────────┐    ┌──────────────┐
│ YAML Schema │───▶│ Parser &     │───▶│ Generation  │───▶│ CSV Output   │
│ Definition  │    │ Validator    │    │ Engine      │    │ Files        │
└─────────────┘    └──────────────┘    └─────────────┘    └──────────────┘
                           │                    │
                           ▼                    ▼
                   ┌──────────────┐    ┌─────────────┐
                   │ Dependency   │    │ Reference   │
                   │ Resolver     │    │ Pool Mgmt   │
                   └──────────────┘    └─────────────┘
```

## 🏗 Core Components

### 1. Schema Layer (`mockmyschema.schema`)

#### Models (`schema/models.py`)
Defines the core data structures using dataclasses:

```python
@dataclass
class ColumnDef:
    """Column definition with type, constraints, and generation parameters."""
    name: str
    type: str
    primary_key: bool = False
    unique: bool = False
    # ... type-specific parameters

@dataclass  
class TableDef:
    """Table definition with columns and metadata."""
    name: str
    rows: int
    columns: Dict[str, ColumnDef]
    
@dataclass
class SchemaDef:
    """Complete schema with tables and global settings."""
    version: str
    tables: Dict[str, TableDef]
    locale: str = "en_US"
```

#### Parser (`schema/parser.py`)
- **YAML Parsing**: Converts YAML to schema objects
- **Validation**: Comprehensive validation with detailed error messages
- **Reference Validation**: Ensures foreign key integrity
- **Type Checking**: Validates supported column types and parameters

#### Dependency Resolver (`schema/resolver.py`)
- **DAG Construction**: Builds dependency graph from foreign key relationships
- **Topological Sort**: Determines generation order using Kahn's algorithm
- **Cycle Detection**: Identifies and reports circular dependencies
- **Parallel Analysis**: Identifies tables that can be generated concurrently

### 2. Generation Layer (`mockmyschema.generators`)

#### Engine (`generators/engine.py`)
The central orchestrator that:
- **Coordinates Generation**: Manages the complete generation pipeline
- **Memory Management**: Implements chunked generation for large datasets
- **Reference Pool Management**: Creates and maintains foreign key pools
- **Progress Tracking**: Provides detailed progress information
- **Error Handling**: Comprehensive error handling with context

#### Primitive Generator (`generators/primitives.py`)
Handles basic data types:
- **Sequence**: Auto-increment with configurable start/step
- **UUID**: UUID v4 generation
- **Numeric**: Integer, float, decimal with precision control
- **String**: Random strings with length/content constraints
- **Boolean**: Configurable true/false probability
- **Enum**: Weighted random selection

#### Semantic Generator (`generators/semantic.py`)
Uses Faker for realistic data:
- **Locale Support**: Configurable locale for region-specific data
- **Type Mapping**: Maps schema types to Faker providers
- **Constraint Application**: Applies length, format constraints
- **Uniqueness**: Generates unique values when required
- **Fallback Handling**: Graceful degradation for unsupported locales

#### Temporal Generator (`generators/temporal.py`)
Handles datetime and date types:
- **Range Generation**: Values within start/end bounds
- **Distribution Support**: Various temporal distributions
- **Ordering Constraints**: 'After' relationships for logical sequences
- **Format Flexibility**: Multiple input/output formats

#### Reference Generator (`generators/reference.py`)
Manages foreign key relationships:
- **Pool Management**: Efficient storage and sampling of reference values
- **Distribution Control**: Uniform, Zipf, normal distribution sampling
- **Memory Optimization**: Lazy loading and efficient storage
- **Integrity Validation**: Ensures all references are valid

#### Distribution Generator (`generators/distribution.py`)
Provides statistical distributions using NumPy:
- **Vectorized Operations**: Efficient batch generation
- **Multiple Distributions**: Uniform, normal, log-normal, Zipf, exponential
- **Parameter Validation**: Bounds checking and parameter normalization
- **Reproducibility**: Seed-based deterministic generation

### 3. Output Layer (`mockmyschema.writers`)

#### CSV Writer (`writers/csv_writer.py`)
- **Chunked Writing**: Streams data to avoid memory issues
- **Compression Support**: Optional gzip compression
- **Format Control**: Configurable delimiters, quoting
- **Validation**: Output validation and statistics

### 4. CLI Layer (`mockmyschema.cli`)

Built with Click framework:
- **Rich Interface**: Colored output, progress bars
- **Template System**: Built-in schema templates
- **Validation Tools**: Schema validation without generation
- **Flexible Options**: Comprehensive configuration options

## 🎯 Schema Format Specification

### Basic Structure
```yaml
version: "1.0"                    # Required: Schema version
locale: en_US                     # Optional: Default locale for semantic types
seed: 12345                       # Optional: Global random seed
default_chunk_size: 100_000       # Optional: Default chunk size

tables:
  table_name:
    rows: 1000                    # Required: Number of rows to generate
    chunk_size: 50_000            # Optional: Override default chunk size
    columns:
      column_name:
        type: string              # Required: Column data type
        primary_key: true         # Optional: Primary key flag
        unique: true              # Optional: Unique constraint
        nullable: false           # Optional: Allow null values
        # Type-specific parameters...
```

### Column Type Specifications

#### Primitive Types

**Sequence (Auto-increment)**
```yaml
id:
  type: sequence
  primary_key: true
  start: 1                        # Starting value (default: 1)
  step: 1                         # Increment step (default: 1)
```

**UUID**
```yaml
uuid_col:
  type: uuid
  primary_key: true
```

**Integer**
```yaml
age:
  type: int
  min_value: 18                   # Minimum value
  max_value: 80                   # Maximum value
  distribution: normal            # Distribution type
```

**Float**
```yaml
price:
  type: float
  min_value: 0.0
  max_value: 1000.0
  precision: 2                    # Decimal places
  distribution: lognormal
```

**Decimal (High-precision)**
```yaml
balance:
  type: decimal
  min_value: -1000.00
  max_value: 100000.00
  precision: 15                   # Total digits
  scale: 2                        # Decimal places
  distribution: normal
```

**String**
```yaml
name:
  type: string
  min_length: 5
  max_length: 50
  prefix: "user_"                 # Optional prefix
  suffix: "_001"                  # Optional suffix
```

**Boolean**
```yaml
is_active:
  type: bool
  true_pct: 0.85                  # Probability of true (0.0-1.0)
```

**Enum**
```yaml
status:
  type: enum
  values: [active, inactive, pending]
  weights: [70, 20, 10]           # Optional weights (will be normalized)
```

#### Semantic Types

**Names**
```yaml
full_name:
  type: name
  locale: en_US                   # Optional locale override

first_name:
  type: first_name
  
last_name:
  type: last_name
```

**Contact Information**
```yaml
email:
  type: email
  unique: true                    # Enforce uniqueness
  
phone:
  type: phone
  
address:
  type: address
```

**Geographic Data**
```yaml
city:
  type: city
  
country:
  type: country
```

**Business Data**
```yaml
company:
  type: company
  
job_title:
  type: job
```

**Text Content**
```yaml
description:
  type: text
  max_length: 500                 # Approximate maximum length
  
paragraph:
  type: paragraph
  
sentence:
  type: sentence
```

#### Temporal Types

**DateTime**
```yaml
created_at:
  type: datetime
  start: "2020-01-01"            # Start date/datetime
  end: "2024-12-31"              # End date/datetime
  after: users.signup_date       # Must come after another column
  distribution: uniform
```

**Date**
```yaml
birth_date:
  type: date
  start: "1950-01-01"
  end: "2005-12-31"
  distribution: normal
```

#### Reference Types

**Foreign Key**
```yaml
user_id:
  type: ref
  table: users                    # Referenced table
  column: id                      # Referenced column
  distribution: zipf              # How to sample references
  unique: false                   # Allow duplicate references
```

### Distribution Types

#### Uniform Distribution
Equal probability for all values within range.
```yaml
distribution: uniform             # Default for most types
```

#### Normal Distribution
Bell curve distribution around a mean.
```yaml
distribution: normal
mean: 50                          # Distribution mean (optional)
std: 10                           # Standard deviation (optional)
```

#### Log-Normal Distribution
Right-skewed distribution, good for prices, sizes, incomes.
```yaml
distribution: lognormal
mean: 0.0                         # Log-space mean (optional)
sigma: 1.0                        # Log-space std dev (optional)
```

#### Zipf Distribution
Power-law distribution, models popularity, frequency.
```yaml
distribution: zipf
a: 2.0                            # Zipf parameter (optional, > 1.0)
```

#### Exponential Distribution
Models time intervals, queue lengths.
```yaml
distribution: exponential
scale: 1.0                        # Scale parameter (optional)
```

#### Beta Distribution
Bounded distribution between 0 and 1, then scaled.
```yaml
distribution: beta
alpha: 2.0                        # Shape parameter (optional)
beta: 5.0                         # Shape parameter (optional)
```

## 🔄 Generation Flow

### 1. Schema Processing
```
YAML Input → Parser → Validation → Model Objects
                ↓
        Dependency Analysis → Generation Order
```

### 2. Table Generation
For each table in dependency order:
```
1. Initialize generators (primitive, semantic, temporal, reference)
2. Create reference pools from dependencies
3. Generate data in chunks:
   - For each chunk:
     - Generate each column based on type
     - Apply constraints (unique, nullable, etc.)
     - Validate relationships
     - Write to CSV
4. Register reference pools for dependent tables
```

### 3. Reference Pool Management
```
Primary Table Generation:
├── Generate primary key values
├── Store in reference pool
└── Make available to dependent tables

Dependent Table Generation:
├── Load reference pools
├── Sample with specified distribution
└── Ensure referential integrity
```

## 🧠 Memory Management

### Chunked Generation
- **Problem**: Large datasets can exceed available memory
- **Solution**: Process data in configurable chunks
- **Implementation**: 
  - Default 100K rows per chunk
  - Configurable per table
  - Streaming CSV output

### Reference Pool Optimization
- **Problem**: Reference pools for large tables consume memory
- **Solution**: Smart pool management strategies
- **Implementation**:
  - For sequence types: Generate ranges instead of storing values
  - For large pools: Sample and store subset
  - Lazy loading: Load pools only when needed

### Generator State Management
- **Problem**: Generators need to maintain state across chunks
- **Solution**: Stateless generator design
- **Implementation**:
  - Use seed-based generation for reproducibility
  - Pass state as parameters, don't store in generators
  - Independent chunk generation

## 🎲 Deterministic Generation

### Seed Management
```python
# Global seed affects all generators
schema.seed = 12345

# Each generator uses derived seeds
primitive_gen = PrimitiveGenerator(seed=seed)
semantic_gen = SemanticGenerator(seed=seed + 1)
temporal_gen = TemporalGenerator(seed=seed + 2)
reference_gen = ReferenceGenerator(seed=seed + 3)
```

### Reproducibility Guarantees
- **Same schema + same seed = identical output**
- **Cross-platform consistency**: Uses NumPy's PCG64 generator
- **Chunk independence**: Each chunk uses deterministic seed offset

## 🔍 Error Handling & Validation

### Schema Validation Levels

#### Syntax Validation
- YAML structure validity
- Required field presence
- Data type correctness

#### Semantic Validation
- Column type support
- Parameter compatibility
- Value range validation

#### Relationship Validation
- Foreign key target existence
- Primary key uniqueness
- Circular dependency detection

#### Constraint Validation
- Unique constraint feasibility
- Reference pool sufficiency
- Temporal constraint logic

### Error Reporting
```python
# Detailed error messages with context
"Table 'orders' column 'customer_id': references unknown table 'customers'"
"Column 'users.email': enum type requires 'values' parameter"
"Circular dependency detected: orders → customers → orders"
```

## 📊 Performance Characteristics

### Generation Speed
- **Primitive types**: ~1M rows/second
- **Semantic types**: ~100K rows/second (Faker overhead)
- **Reference types**: ~500K rows/second (pool lookup)
- **Temporal types**: ~200K rows/second (datetime parsing)

### Memory Usage
- **Base overhead**: ~50MB (generators, pools)
- **Per chunk**: ~10-20MB for 100K rows
- **Reference pools**: ~1-8 bytes per reference value

### Scaling Characteristics
- **Linear scaling**: Generation time scales linearly with row count
- **Constant memory**: Memory usage independent of total dataset size
- **I/O bound**: Large datasets limited by disk write speed

## 🚀 Extension Points

### Custom Generators
```python
# Add custom semantic types
class CustomSemanticGenerator(SemanticGenerator):
    TYPE_MAPPING = {
        **SemanticGenerator.TYPE_MAPPING,
        "custom_type": "custom_provider_method"
    }
```

### Custom Distributions
```python
# Add custom distributions
class CustomDistributionGenerator(DistributionGenerator):
    def custom_distribution(self, size: int, **kwargs):
        # Custom distribution logic
        pass
```

### Custom Writers
```python
# Add new output formats
class ParquetWriter:
    def write_chunk(self, file_path, chunk_data, write_header):
        # Parquet output logic
        pass
```

## 🔮 Future Enhancements

### Performance Optimization
- **Parallel Generation**: Multi-core processing for independent tables
- **Vectorized Operations**: More NumPy usage for string operations
- **JIT Compilation**: Numba acceleration for hot paths

### Advanced Features
- **Graph Relationships**: Many-to-many relationships
- **Complex Constraints**: Cross-column constraints
- **Data Evolution**: Time-series and versioned data

### Output Formats
- **Parquet**: Columnar format for analytics
- **JSON**: Nested document structures
- **Database**: Direct database insertion
- **Streaming**: Kafka, message queue outputs

---

*This design document is a living document that evolves with the codebase. Please keep it updated as the architecture changes.*