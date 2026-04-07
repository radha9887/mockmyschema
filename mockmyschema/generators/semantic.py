"""Semantic data generators using Faker for realistic data."""

from faker import Faker
from typing import List, Optional, Any
import numpy as np

from .distribution import DistributionGenerator


class SemanticGenerator:
    """Generates semantic data types using Faker."""
    
    # Mapping of semantic types to Faker provider methods
    TYPE_MAPPING = {
        "name": "name",
        "first_name": "first_name", 
        "last_name": "last_name",
        "email": "email",
        "phone": "phone_number",
        "address": "address",
        "city": "city",
        "country": "country",
        "company": "company",
        "text": "text",
        "paragraph": "paragraph",
        "sentence": "sentence",
        "word": "word",
        "date_of_birth": "date_of_birth",
        "ssn": "ssn",
        "credit_card": "credit_card_number",
        "iban": "iban",
        "job": "job",
        "url": "url",
        "domain": "domain_name",
        "ipv4": "ipv4",
        "ipv6": "ipv6",
        "mac_address": "mac_address",
        "user_agent": "user_agent",
        "currency_code": "currency_code",
        "color": "color_name",
    }
    
    def __init__(self, locale: str = "en_US", seed: Optional[int] = None):
        """Initialize with locale and optional seed."""
        self.faker = Faker(locale)
        if seed is not None:
            Faker.seed(seed)
        self.locale = locale
        self.dist_gen = DistributionGenerator(seed)
        
    def generate_values(self, size: int, semantic_type: str, **kwargs) -> List[Any]:
        """
        Generate semantic values of the specified type.
        
        Args:
            size: Number of values to generate
            semantic_type: Type of semantic data (name, email, etc.)
            **kwargs: Additional parameters for the faker method
            
        Returns:
            List of generated values
        """
        semantic_type = semantic_type.lower()
        
        if semantic_type not in self.TYPE_MAPPING:
            raise ValueError(f"Unsupported semantic type: {semantic_type}. "
                           f"Supported types: {', '.join(self.TYPE_MAPPING.keys())}")
        
        faker_method = self.TYPE_MAPPING[semantic_type]
        
        # Get the actual method from faker
        if not hasattr(self.faker, faker_method):
            # Fallback to a basic method if not available in this locale
            faker_method = "word"
        
        method = getattr(self.faker, faker_method)
        
        # Generate values
        values = []
        for _ in range(size):
            try:
                if kwargs:
                    # Pass additional parameters to the faker method
                    value = method(**kwargs)
                else:
                    value = method()
                values.append(value)
            except Exception:
                # Fallback to a safe default
                values.append(self._get_fallback_value(semantic_type))
        
        return values
    
    def _get_fallback_value(self, semantic_type: str) -> str:
        """Get a fallback value when Faker method fails."""
        fallbacks = {
            "name": "John Doe",
            "first_name": "John",
            "last_name": "Doe", 
            "email": "user@example.com",
            "phone": "+1-555-123-4567",
            "address": "123 Main St, City, State",
            "city": "New York",
            "country": "United States",
            "company": "ACME Corp",
            "text": "Lorem ipsum dolor sit amet",
            "paragraph": "Lorem ipsum dolor sit amet, consectetur adipiscing elit.",
            "sentence": "Lorem ipsum dolor sit amet.",
            "word": "lorem",
        }
        return fallbacks.get(semantic_type, "placeholder")
    
    def generate_with_constraints(self, column_def, size: int) -> List[Any]:
        """
        Generate semantic values based on column definition.
        
        Args:
            column_def: ColumnDef instance
            size: Number of values to generate
            
        Returns:
            List of generated values
        """
        semantic_type = column_def.type.lower()
        
        # Prepare faker kwargs from column definition
        faker_kwargs = {}
        
        # Handle text length constraints
        if semantic_type in ["text", "paragraph"]:
            if column_def.max_length:
                faker_kwargs["max_nb_chars"] = column_def.max_length
            if column_def.min_length:
                # Faker doesn't have min_chars, but we can generate and truncate if needed
                pass
                
        # Handle date constraints for date_of_birth
        if semantic_type == "date_of_birth":
            if column_def.start:
                faker_kwargs["minimum_age"] = 0  # Could be calculated from start date
            if column_def.end:
                faker_kwargs["maximum_age"] = 100  # Could be calculated from end date
        
        # Add any extra parameters from column definition
        faker_kwargs.update(column_def.extra_params)
        
        # Generate the values
        values = self.generate_values(size, semantic_type, **faker_kwargs)
        
        # Apply additional constraints
        values = self._apply_length_constraints(values, column_def)
        values = self._apply_prefix_suffix(values, column_def)
        
        return values
    
    def _apply_length_constraints(self, values: List[Any], column_def) -> List[str]:
        """Apply min/max length constraints to string values."""
        min_length = column_def.min_length
        max_length = column_def.max_length
        
        if min_length is None and max_length is None:
            return [str(v) for v in values]
        
        result = []
        for value in values:
            str_value = str(value)
            
            # Truncate if too long
            if max_length and len(str_value) > max_length:
                str_value = str_value[:max_length]
            
            # Pad if too short
            if min_length and len(str_value) < min_length:
                # Pad with repeated content or spaces
                padding_needed = min_length - len(str_value)
                if column_def.type in ["text", "paragraph", "sentence"]:
                    # For text types, repeat words
                    words = str_value.split()
                    if words:
                        while len(str_value) < min_length:
                            str_value += " " + self.faker.word()
                        str_value = str_value[:min_length]
                    else:
                        str_value = self.faker.text(max_nb_chars=min_length)[:min_length]
                else:
                    # For other types, just pad with spaces or repeat
                    str_value = str_value.ljust(min_length)
            
            result.append(str_value)
        
        return result
    
    def _apply_prefix_suffix(self, values: List[str], column_def) -> List[str]:
        """Apply prefix and suffix to values."""
        prefix = column_def.prefix or ""
        suffix = column_def.suffix or ""
        
        if not prefix and not suffix:
            return values
        
        return [f"{prefix}{value}{suffix}" for value in values]
    
    def generate_unique_values(self, size: int, semantic_type: str, max_attempts: int = None, **kwargs) -> List[Any]:
        """
        Generate unique semantic values.
        
        Args:
            size: Number of unique values needed
            semantic_type: Type of semantic data
            max_attempts: Maximum attempts to generate unique values (default: size * 10)
            **kwargs: Additional parameters for faker method
            
        Returns:
            List of unique values
        """
        if max_attempts is None:
            max_attempts = size * 10
        
        unique_values = set()
        attempts = 0
        
        while len(unique_values) < size and attempts < max_attempts:
            batch_size = min(1000, size - len(unique_values) + 100)  # Generate in batches
            new_values = self.generate_values(batch_size, semantic_type, **kwargs)
            
            for value in new_values:
                if len(unique_values) >= size:
                    break
                unique_values.add(str(value))  # Convert to string for uniqueness check
                
            attempts += batch_size
        
        if len(unique_values) < size:
            # If we can't generate enough unique values, pad with numbered variants
            base_values = list(unique_values)
            while len(unique_values) < size:
                for base_value in base_values:
                    if len(unique_values) >= size:
                        break
                    counter = len(unique_values) - len(base_values) + 1
                    unique_values.add(f"{base_value}_{counter}")
        
        result = list(unique_values)[:size]
        
        # Convert back to appropriate types if needed
        if semantic_type == "email":
            # Ensure email format is maintained
            result = [val if "@" in val else f"{val}@example.com" for val in result]
            
        return result
    
    def change_locale(self, locale: str):
        """Change the locale for faker."""
        self.faker = Faker(locale)
        self.locale = locale
    
    def get_supported_types(self) -> List[str]:
        """Get list of supported semantic types."""
        return list(self.TYPE_MAPPING.keys())
    
    def validate_type(self, semantic_type: str) -> bool:
        """Validate if a semantic type is supported."""
        return semantic_type.lower() in self.TYPE_MAPPING