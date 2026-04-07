"""Statistical distribution generators using numpy."""

import numpy as np
from typing import Union, Optional, List


class DistributionGenerator:
    """Generates values according to various statistical distributions."""
    
    def __init__(self, seed: Optional[int] = None):
        """Initialize with optional random seed."""
        self.rng = np.random.default_rng(seed)
    
    def uniform(self, size: int, min_val: Union[int, float] = 0, max_val: Union[int, float] = 1) -> np.ndarray:
        """Generate uniformly distributed values."""
        return self.rng.uniform(min_val, max_val, size)
    
    def uniform_int(self, size: int, min_val: int = 0, max_val: int = 100) -> np.ndarray:
        """Generate uniformly distributed integers."""
        return self.rng.integers(min_val, max_val + 1, size)
    
    def normal(self, size: int, mean: float = 0.0, std: float = 1.0, 
               min_val: Optional[float] = None, max_val: Optional[float] = None) -> np.ndarray:
        """Generate normally distributed values with optional bounds."""
        values = self.rng.normal(mean, std, size)
        
        # Apply bounds if specified
        if min_val is not None:
            values = np.maximum(values, min_val)
        if max_val is not None:
            values = np.minimum(values, max_val)
            
        return values
    
    def lognormal(self, size: int, mean: float = 0.0, sigma: float = 1.0,
                  min_val: Optional[float] = None, max_val: Optional[float] = None) -> np.ndarray:
        """Generate log-normally distributed values with optional bounds."""
        values = self.rng.lognormal(mean, sigma, size)
        
        # Apply bounds if specified
        if min_val is not None:
            values = np.maximum(values, min_val)
        if max_val is not None:
            values = np.minimum(values, max_val)
            
        return values
    
    def zipf(self, size: int, a: float = 2.0, max_val: Optional[int] = None) -> np.ndarray:
        """
        Generate Zipf distributed values.
        
        Args:
            size: Number of values to generate
            a: Zipf parameter (must be > 1.0)
            max_val: Maximum value (clips larger values)
        """
        if a <= 1.0:
            a = 2.0  # Default safe value
            
        values = self.rng.zipf(a, size)
        
        if max_val is not None:
            values = np.minimum(values, max_val)
            
        return values
    
    def weighted_choice(self, size: int, values: List[Union[str, int, float]], 
                       weights: List[float]) -> np.ndarray:
        """
        Generate weighted random choices.
        
        Args:
            size: Number of values to generate
            values: List of possible values
            weights: List of weights (will be normalized)
        """
        if len(values) != len(weights):
            raise ValueError("Values and weights must have the same length")
            
        # Normalize weights
        weights = np.array(weights, dtype=float)
        weights = weights / weights.sum()
        
        # Generate choices
        indices = self.rng.choice(len(values), size=size, p=weights)
        return np.array([values[i] for i in indices])
    
    def beta(self, size: int, alpha: float = 2.0, beta: float = 5.0,
             min_val: float = 0.0, max_val: float = 1.0) -> np.ndarray:
        """Generate beta distributed values scaled to [min_val, max_val]."""
        values = self.rng.beta(alpha, beta, size)
        return min_val + values * (max_val - min_val)
    
    def exponential(self, size: int, scale: float = 1.0, 
                   min_val: Optional[float] = None, max_val: Optional[float] = None) -> np.ndarray:
        """Generate exponentially distributed values with optional bounds."""
        values = self.rng.exponential(scale, size)
        
        # Apply bounds if specified
        if min_val is not None:
            values = np.maximum(values, min_val)
        if max_val is not None:
            values = np.minimum(values, max_val)
            
        return values
    
    def pareto(self, size: int, a: float = 1.16, min_val: float = 1.0,
              max_val: Optional[float] = None) -> np.ndarray:
        """Generate Pareto distributed values with optional maximum."""
        values = (self.rng.pareto(a, size) + 1) * min_val
        
        if max_val is not None:
            values = np.minimum(values, max_val)
            
        return values
    
    def apply_distribution(self, size: int, distribution: str, **kwargs) -> np.ndarray:
        """
        Apply a distribution by name with parameters.
        
        Args:
            size: Number of values to generate
            distribution: Distribution name
            **kwargs: Distribution-specific parameters
        """
        distribution = distribution.lower().strip()
        
        if distribution == "uniform":
            return self.uniform(size, kwargs.get("min_val", 0), kwargs.get("max_val", 1))
        elif distribution == "normal":
            return self.normal(size, kwargs.get("mean", 0), kwargs.get("std", 1),
                             kwargs.get("min_val"), kwargs.get("max_val"))
        elif distribution == "lognormal":
            return self.lognormal(size, kwargs.get("mean", 0), kwargs.get("sigma", 1),
                                kwargs.get("min_val"), kwargs.get("max_val"))
        elif distribution == "zipf":
            return self.zipf(size, kwargs.get("a", 2.0), kwargs.get("max_val"))
        elif distribution == "weighted":
            return self.weighted_choice(size, kwargs.get("values", []), kwargs.get("weights", []))
        elif distribution == "beta":
            return self.beta(size, kwargs.get("alpha", 2.0), kwargs.get("beta", 5.0),
                           kwargs.get("min_val", 0.0), kwargs.get("max_val", 1.0))
        elif distribution == "exponential":
            return self.exponential(size, kwargs.get("scale", 1.0),
                                  kwargs.get("min_val"), kwargs.get("max_val"))
        elif distribution == "pareto":
            return self.pareto(size, kwargs.get("a", 1.16), kwargs.get("min_val", 1.0),
                             kwargs.get("max_val"))
        else:
            # Default to uniform
            return self.uniform(size, kwargs.get("min_val", 0), kwargs.get("max_val", 1))
    
    def choice(self, size: int, values: List[Union[str, int, float]], 
              replace: bool = True) -> np.ndarray:
        """Generate random choices from a list of values."""
        return self.rng.choice(values, size=size, replace=replace)
    
    def shuffle(self, values: List) -> List:
        """Shuffle a list in place and return it."""
        values_array = np.array(values)
        self.rng.shuffle(values_array)
        return values_array.tolist()