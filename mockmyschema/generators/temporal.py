"""Temporal data generators for datetime and date types."""

import numpy as np
from datetime import datetime, date, timedelta
from typing import List, Optional, Union, Dict, Any

from .distribution import DistributionGenerator


class TemporalGenerator:
    """Generates temporal data with constraints and relationships."""
    
    def __init__(self, seed: Optional[int] = None):
        """Initialize with optional random seed."""
        self.dist_gen = DistributionGenerator(seed)
        self.rng = np.random.default_rng(seed)
    
    def generate_datetime(self, size: int, start: Union[str, datetime] = None,
                         end: Union[str, datetime] = None,
                         distribution: str = "uniform") -> List[datetime]:
        """
        Generate datetime values between start and end dates.
        
        Args:
            size: Number of values to generate
            start: Start datetime (string or datetime object)
            end: End datetime (string or datetime object)
            distribution: Distribution type
            
        Returns:
            List of datetime objects
        """
        # Parse start and end dates
        start_dt = self._parse_datetime(start) if start else datetime(2020, 1, 1)
        end_dt = self._parse_datetime(end) if end else datetime.now()
        
        if start_dt >= end_dt:
            raise ValueError(f"Start date {start_dt} must be before end date {end_dt}")
        
        # Convert to timestamps for easier calculation
        start_timestamp = start_dt.timestamp()
        end_timestamp = end_dt.timestamp()
        
        # Generate timestamp values based on distribution
        if distribution == "uniform":
            timestamps = self.dist_gen.uniform(size, start_timestamp, end_timestamp)
        else:
            # Apply distribution within the time range
            timestamps = self.dist_gen.apply_distribution(
                size, distribution, 
                min_val=start_timestamp, 
                max_val=end_timestamp
            )
        
        # Convert back to datetime objects
        return [datetime.fromtimestamp(ts) for ts in timestamps]
    
    def generate_date(self, size: int, start: Union[str, date] = None,
                     end: Union[str, date] = None,
                     distribution: str = "uniform") -> List[date]:
        """
        Generate date values between start and end dates.
        
        Args:
            size: Number of values to generate
            start: Start date (string or date object)
            end: End date (string or date object)
            distribution: Distribution type
            
        Returns:
            List of date objects
        """
        # Parse start and end dates
        start_date = self._parse_date(start) if start else date(2020, 1, 1)
        end_date = self._parse_date(end) if end else date.today()
        
        if start_date >= end_date:
            raise ValueError(f"Start date {start_date} must be before end date {end_date}")
        
        # Convert to ordinal numbers for easier calculation
        start_ordinal = start_date.toordinal()
        end_ordinal = end_date.toordinal()
        
        # Generate ordinal values based on distribution
        if distribution == "uniform":
            ordinals = self.dist_gen.uniform_int(size, start_ordinal, end_ordinal)
        else:
            # Apply distribution within the date range
            values = self.dist_gen.apply_distribution(
                size, distribution,
                min_val=start_ordinal,
                max_val=end_ordinal
            )
            ordinals = np.round(values).astype(int)
        
        # Convert back to date objects
        return [date.fromordinal(ordinal) for ordinal in ordinals]
    
    def generate_with_after_constraint(self, size: int, column_def,
                                     reference_values: List[Union[datetime, date]]) -> List[Union[datetime, date]]:
        """
        Generate temporal values that come after reference values.
        
        Args:
            size: Number of values to generate
            column_def: Column definition with temporal constraints
            reference_values: List of reference datetime/date values to come after
            
        Returns:
            List of temporal values
        """
        if len(reference_values) != size:
            raise ValueError("Reference values count must match size")
        
        is_datetime = column_def.type == "datetime"
        end_constraint = self._parse_datetime(column_def.end) if column_def.end else None
        
        results = []
        
        for ref_value in reference_values:
            if ref_value is None:
                # If reference is null, generate within the base range
                if is_datetime:
                    start_dt = self._parse_datetime(column_def.start) if column_def.start else datetime(2020, 1, 1)
                    end_dt = end_constraint or datetime.now()
                    value = self.generate_datetime(1, start_dt, end_dt, column_def.distribution)[0]
                else:
                    start_dt = self._parse_date(column_def.start) if column_def.start else date(2020, 1, 1)
                    end_dt = end_constraint.date() if end_constraint else date.today()
                    value = self.generate_date(1, start_dt, end_dt, column_def.distribution)[0]
            else:
                # Generate a value after the reference
                if is_datetime:
                    # Add some random time after the reference
                    max_days_after = 365  # Default to within a year
                    if end_constraint:
                        max_days_after = min(max_days_after, (end_constraint - ref_value).days)
                    
                    if max_days_after <= 0:
                        value = ref_value  # Can't go further
                    else:
                        days_after = self.rng.exponential(30)  # Average 30 days later
                        days_after = min(days_after, max_days_after)
                        
                        # Add some random hours/minutes as well
                        hours_after = self.rng.exponential(12)  # Average 12 hours later
                        value = ref_value + timedelta(days=days_after, hours=hours_after)
                        
                        if end_constraint and value > end_constraint:
                            value = end_constraint
                else:
                    # For dates, add random days after
                    max_days_after = 365
                    if end_constraint:
                        max_days_after = min(max_days_after, (end_constraint.date() - ref_value).days)
                    
                    if max_days_after <= 0:
                        value = ref_value
                    else:
                        days_after = max(1, int(self.rng.exponential(30)))  # At least 1 day later
                        days_after = min(days_after, max_days_after)
                        value = ref_value + timedelta(days=days_after)
                        
                        if end_constraint and value > end_constraint.date():
                            value = end_constraint.date()
            
            results.append(value)
        
        return results
    
    def generate_with_constraints(self, column_def, size: int,
                                reference_data: Optional[Dict[str, List[Any]]] = None) -> List[Union[datetime, date]]:
        """
        Generate temporal values based on column definition and constraints.
        
        Args:
            column_def: ColumnDef instance with temporal constraints
            size: Number of values to generate
            reference_data: Dictionary containing reference data for 'after' constraints
            
        Returns:
            List of datetime or date values
        """
        is_datetime = column_def.type == "datetime"
        
        # Check for 'after' constraint
        if column_def.after and reference_data:
            # Parse the reference (table.column format)
            if "." in column_def.after:
                ref_table, ref_column = column_def.after.split(".", 1)
                if ref_table in reference_data and ref_column in reference_data[ref_table]:
                    reference_values = reference_data[ref_table][ref_column]
                    return self.generate_with_after_constraint(size, column_def, reference_values)
        
        # Generate values within the specified range
        if is_datetime:
            return self.generate_datetime(
                size,
                start=column_def.start,
                end=column_def.end,
                distribution=column_def.distribution or "uniform"
            )
        else:
            return self.generate_date(
                size,
                start=column_def.start,
                end=column_def.end,
                distribution=column_def.distribution or "uniform"
            )
    
    def _parse_datetime(self, dt_input: Union[str, datetime]) -> datetime:
        """Parse datetime from string or return datetime object."""
        if isinstance(dt_input, datetime):
            return dt_input
        elif isinstance(dt_input, str):
            # Try common datetime formats
            formats = [
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d %H:%M",
                "%Y-%m-%d",
                "%m/%d/%Y %H:%M:%S",
                "%m/%d/%Y %H:%M",
                "%m/%d/%Y",
                "%d/%m/%Y",
                "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%dT%H:%M:%SZ",
            ]
            
            for fmt in formats:
                try:
                    return datetime.strptime(dt_input, fmt)
                except ValueError:
                    continue
            
            # If all formats fail, raise error
            raise ValueError(f"Unable to parse datetime: {dt_input}")
        else:
            raise ValueError(f"Invalid datetime input: {dt_input}")
    
    def _parse_date(self, date_input: Union[str, date, datetime]) -> date:
        """Parse date from string or return date object."""
        if isinstance(date_input, date):
            return date_input
        elif isinstance(date_input, datetime):
            return date_input.date()
        elif isinstance(date_input, str):
            # Parse as datetime first, then extract date
            dt = self._parse_datetime(date_input)
            return dt.date()
        else:
            raise ValueError(f"Invalid date input: {date_input}")
    
    def format_values(self, values: List[Union[datetime, date]], 
                     format_string: Optional[str] = None) -> List[str]:
        """
        Format temporal values as strings.
        
        Args:
            values: List of datetime or date objects
            format_string: Format string (default: ISO format)
            
        Returns:
            List of formatted strings
        """
        if not format_string:
            # Use ISO format by default
            return [val.isoformat() if val else None for val in values]
        
        formatted = []
        for val in values:
            if val is None:
                formatted.append(None)
            else:
                try:
                    formatted.append(val.strftime(format_string))
                except:
                    formatted.append(val.isoformat())
        
        return formatted
    
    def validate_date_range(self, start: Union[str, datetime, date], 
                          end: Union[str, datetime, date]) -> bool:
        """Validate that start date is before end date."""
        try:
            start_parsed = self._parse_datetime(start) if isinstance(start, str) else start
            end_parsed = self._parse_datetime(end) if isinstance(end, str) else end
            return start_parsed < end_parsed
        except:
            return False