"""CSV writer with chunked output and compression support."""

import csv
import gzip
from pathlib import Path
from typing import Dict, List, Any, Optional, Union
import tempfile
import shutil


class CSVWriter:
    """Writes data to CSV files with chunked output and optional compression."""
    
    def __init__(self, delimiter: str = ",", quoting: int = csv.QUOTE_MINIMAL, 
                 compress: bool = False, encoding: str = "utf-8"):
        """
        Initialize CSV writer.
        
        Args:
            delimiter: CSV field delimiter
            quoting: CSV quoting style
            compress: Whether to gzip compress output
            encoding: File encoding
        """
        self.delimiter = delimiter
        self.quoting = quoting
        self.compress = compress
        self.encoding = encoding
    
    def write_chunk(self, file_path: Union[str, Path], chunk_data: Dict[str, List[Any]], 
                   write_header: bool = True, mode: str = "a"):
        """
        Write a chunk of data to CSV file.
        
        Args:
            file_path: Output file path
            chunk_data: Dictionary of column_name -> list_of_values
            write_header: Whether to write column headers
            mode: File open mode ('w' for overwrite, 'a' for append)
        """
        file_path = Path(file_path)
        
        # Validate input data
        if not chunk_data:
            return
        
        columns = list(chunk_data.keys())
        num_rows = len(next(iter(chunk_data.values())))
        
        # Validate all columns have same length
        for col_name, values in chunk_data.items():
            if len(values) != num_rows:
                raise ValueError(f"Column '{col_name}' has {len(values)} rows, expected {num_rows}")
        
        # Determine if we need compression
        output_compressed = self.compress or file_path.suffix.lower() == '.gz'
        
        # Open file for writing
        if output_compressed:
            if not file_path.name.endswith('.gz'):
                file_path = file_path.with_suffix(file_path.suffix + '.gz')
            
            with gzip.open(file_path, 'wt', encoding=self.encoding, newline='') as f:
                self._write_data(f, chunk_data, columns, num_rows, write_header)
        else:
            with open(file_path, mode, encoding=self.encoding, newline='') as f:
                self._write_data(f, chunk_data, columns, num_rows, write_header)
    
    def _write_data(self, file_handle, chunk_data: Dict[str, List[Any]], 
                   columns: List[str], num_rows: int, write_header: bool):
        """Write data to an open file handle."""
        writer = csv.writer(file_handle, delimiter=self.delimiter, quoting=self.quoting)
        
        # Write header if requested
        if write_header:
            writer.writerow(columns)
        
        # Write data rows
        for row_idx in range(num_rows):
            row = []
            for col_name in columns:
                value = chunk_data[col_name][row_idx]
                row.append(self._format_value(value))
            writer.writerow(row)
    
    def _format_value(self, value: Any) -> str:
        """Format a value for CSV output."""
        if value is None:
            return ""
        elif isinstance(value, bool):
            return "true" if value else "false"
        elif isinstance(value, (int, float)):
            return str(value)
        elif hasattr(value, 'isoformat'):  # datetime/date objects
            return value.isoformat()
        else:
            return str(value)
    
    def write_complete_table(self, file_path: Union[str, Path], 
                           table_data: Dict[str, List[Any]]):
        """
        Write complete table data to CSV file in one operation.
        
        Args:
            file_path: Output file path
            table_data: Dictionary of column_name -> list_of_values
        """
        self.write_chunk(file_path, table_data, write_header=True, mode="w")
    
    def append_chunk(self, file_path: Union[str, Path], 
                    chunk_data: Dict[str, List[Any]]):
        """
        Append chunk data to existing CSV file.
        
        Args:
            file_path: Output file path
            chunk_data: Dictionary of column_name -> list_of_values
        """
        self.write_chunk(file_path, chunk_data, write_header=False, mode="a")
    
    def create_empty_file(self, file_path: Union[str, Path], columns: List[str]):
        """
        Create an empty CSV file with just headers.
        
        Args:
            file_path: Output file path
            columns: List of column names
        """
        empty_data = {col: [] for col in columns}
        self.write_chunk(file_path, empty_data, write_header=True, mode="w")
    
    def merge_files(self, input_files: List[Union[str, Path]], 
                   output_file: Union[str, Path], remove_input: bool = False):
        """
        Merge multiple CSV files into one.
        
        Args:
            input_files: List of input CSV file paths
            output_file: Output merged file path
            remove_input: Whether to remove input files after merging
        """
        output_file = Path(output_file)
        
        # Determine compression from output file extension
        output_compressed = self.compress or output_file.suffix.lower() == '.gz'
        
        first_file = True
        
        if output_compressed:
            if not output_file.name.endswith('.gz'):
                output_file = output_file.with_suffix(output_file.suffix + '.gz')
            
            with gzip.open(output_file, 'wt', encoding=self.encoding, newline='') as outf:
                self._merge_to_handle(input_files, outf, first_file, remove_input)
        else:
            with open(output_file, 'w', encoding=self.encoding, newline='') as outf:
                self._merge_to_handle(input_files, outf, first_file, remove_input)
    
    def _merge_to_handle(self, input_files: List[Union[str, Path]], 
                        output_handle, first_file: bool, remove_input: bool):
        """Merge files to an open output handle."""
        for i, input_file in enumerate(input_files):
            input_file = Path(input_file)
            
            if not input_file.exists():
                continue
            
            # Determine if input is compressed
            is_compressed = input_file.suffix.lower() == '.gz'
            
            if is_compressed:
                with gzip.open(input_file, 'rt', encoding=self.encoding) as inf:
                    self._copy_file_content(inf, output_handle, 
                                          skip_header=(i > 0 and first_file))
            else:
                with open(input_file, 'r', encoding=self.encoding) as inf:
                    self._copy_file_content(inf, output_handle, 
                                          skip_header=(i > 0 and first_file))
            
            # Remove input file if requested
            if remove_input:
                input_file.unlink()
    
    def _copy_file_content(self, input_handle, output_handle, skip_header: bool):
        """Copy content from input to output handle."""
        for i, line in enumerate(input_handle):
            if skip_header and i == 0:
                continue
            output_handle.write(line)
    
    def validate_csv(self, file_path: Union[str, Path]) -> Dict[str, Any]:
        """
        Validate a CSV file and return statistics.
        
        Args:
            file_path: Path to CSV file
            
        Returns:
            Dictionary with validation results and statistics
        """
        file_path = Path(file_path)
        
        if not file_path.exists():
            return {"valid": False, "error": "File does not exist"}
        
        try:
            is_compressed = file_path.suffix.lower() == '.gz'
            
            row_count = 0
            column_count = 0
            headers = []
            sample_rows = []
            
            if is_compressed:
                with gzip.open(file_path, 'rt', encoding=self.encoding) as f:
                    reader = csv.reader(f, delimiter=self.delimiter)
                    headers = next(reader, [])
                    column_count = len(headers)
                    
                    for i, row in enumerate(reader):
                        row_count += 1
                        if i < 5:  # Store first 5 rows as samples
                            sample_rows.append(row)
            else:
                with open(file_path, 'r', encoding=self.encoding) as f:
                    reader = csv.reader(f, delimiter=self.delimiter)
                    headers = next(reader, [])
                    column_count = len(headers)
                    
                    for i, row in enumerate(reader):
                        row_count += 1
                        if i < 5:  # Store first 5 rows as samples
                            sample_rows.append(row)
            
            file_size = file_path.stat().st_size
            
            return {
                "valid": True,
                "row_count": row_count,
                "column_count": column_count,
                "headers": headers,
                "file_size_bytes": file_size,
                "compressed": is_compressed,
                "sample_rows": sample_rows,
            }
            
        except Exception as e:
            return {"valid": False, "error": str(e)}
    
    def estimate_memory_usage(self, chunk_data: Dict[str, List[Any]]) -> int:
        """
        Estimate memory usage of chunk data in bytes.
        
        Args:
            chunk_data: Dictionary of column data
            
        Returns:
            Estimated memory usage in bytes
        """
        total_bytes = 0
        
        for col_name, values in chunk_data.items():
            # Column name overhead
            total_bytes += len(col_name) * 8  # Rough estimate for string overhead
            
            # Values overhead
            for value in values:
                if value is None:
                    total_bytes += 8  # None reference
                elif isinstance(value, bool):
                    total_bytes += 1
                elif isinstance(value, int):
                    total_bytes += 8
                elif isinstance(value, float):
                    total_bytes += 8
                elif isinstance(value, str):
                    total_bytes += len(value) + 40  # String overhead
                else:
                    total_bytes += 40  # Generic object overhead
        
        return total_bytes