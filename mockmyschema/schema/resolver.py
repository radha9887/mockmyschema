"""Dependency resolution for table generation order."""

from typing import Dict, List, Set
from collections import defaultdict, deque

from .models import SchemaDef, TableDef


class CircularDependencyError(Exception):
    """Raised when circular dependencies are detected."""
    pass


class DependencyResolver:
    """Resolves table dependencies and provides generation order."""
    
    def __init__(self, schema: SchemaDef):
        """Initialize resolver with schema."""
        self.schema = schema
        self.dependencies = self._build_dependency_graph()
    
    def _build_dependency_graph(self) -> Dict[str, Set[str]]:
        """Build a dependency graph where each table depends on referenced tables."""
        dependencies = defaultdict(set)
        
        # Initialize all tables in the graph
        for table_name in self.schema.tables:
            dependencies[table_name]  # Creates empty set if not exists
            
        # Add dependencies based on foreign key references
        for table_name, table in self.schema.tables.items():
            for column in table.get_foreign_key_columns():
                if column.table != table_name:  # Avoid self-references
                    dependencies[table_name].add(column.table)
                    
        return dict(dependencies)
    
    def get_generation_order(self) -> List[str]:
        """
        Get the order in which tables should be generated using topological sort.
        
        Returns:
            List of table names in dependency order (dependencies first).
            
        Raises:
            CircularDependencyError: If circular dependencies are detected.
        """
        # Kahn's algorithm for topological sorting
        in_degree = defaultdict(int)
        
        # Calculate in-degrees
        for table in self.dependencies:
            in_degree[table] = 0
            
        for table, deps in self.dependencies.items():
            for dep in deps:
                in_degree[table] += 1
        
        # Start with nodes that have no dependencies
        queue = deque([table for table, degree in in_degree.items() if degree == 0])
        result = []
        
        while queue:
            current = queue.popleft()
            result.append(current)
            
            # Remove this node from the graph and update in-degrees
            for table, deps in self.dependencies.items():
                if current in deps:
                    in_degree[table] -= 1
                    if in_degree[table] == 0:
                        queue.append(table)
        
        # Check for circular dependencies
        if len(result) != len(self.schema.tables):
            remaining = set(self.schema.tables.keys()) - set(result)
            cycle_info = self._find_cycle(remaining)
            raise CircularDependencyError(
                f"Circular dependency detected among tables: {', '.join(remaining)}. "
                f"Cycle: {' -> '.join(cycle_info)}"
            )
        
        return result
    
    def _find_cycle(self, remaining_tables: Set[str]) -> List[str]:
        """Find a cycle in the remaining tables for better error reporting."""
        visited = set()
        rec_stack = set()
        path = []
        
        def dfs(table: str) -> List[str]:
            if table in rec_stack:
                # Found a cycle, return path from cycle start
                cycle_start = path.index(table)
                return path[cycle_start:] + [table]
            
            if table in visited:
                return []
                
            visited.add(table)
            rec_stack.add(table)
            path.append(table)
            
            # Visit dependencies
            for dep in self.dependencies.get(table, set()):
                if dep in remaining_tables:
                    cycle = dfs(dep)
                    if cycle:
                        return cycle
            
            rec_stack.remove(table)
            path.pop()
            return []
        
        for table in remaining_tables:
            if table not in visited:
                cycle = dfs(table)
                if cycle:
                    return cycle
                    
        return list(remaining_tables)  # Fallback if no specific cycle found
    
    def get_dependencies(self, table_name: str) -> Set[str]:
        """Get direct dependencies of a table."""
        return self.dependencies.get(table_name, set()).copy()
    
    def get_dependents(self, table_name: str) -> Set[str]:
        """Get tables that depend on the given table."""
        dependents = set()
        for table, deps in self.dependencies.items():
            if table_name in deps:
                dependents.add(table)
        return dependents
    
    def is_independent(self, table_name: str) -> bool:
        """Check if a table has no dependencies."""
        return len(self.dependencies.get(table_name, set())) == 0
    
    def validate_no_self_references(self):
        """Validate that no table references itself directly."""
        for table_name, table in self.schema.tables.items():
            for column in table.get_foreign_key_columns():
                if column.table == table_name:
                    raise CircularDependencyError(
                        f"Table {table_name} has self-referencing foreign key in column {column.name}. "
                        f"Self-references are not currently supported."
                    )
    
    def get_dependency_levels(self) -> List[List[str]]:
        """
        Get tables grouped by dependency level.
        
        Level 0: Tables with no dependencies
        Level 1: Tables that depend only on level 0 tables
        Level 2: Tables that depend on level 0 or 1 tables
        And so on...
        
        Returns:
            List of lists, where each inner list contains table names at that level.
        """
        order = self.get_generation_order()
        levels = []
        table_to_level = {}
        
        for table in order:
            # Find the maximum level of dependencies
            max_dep_level = -1
            for dep in self.dependencies.get(table, set()):
                if dep in table_to_level:
                    max_dep_level = max(max_dep_level, table_to_level[dep])
            
            level = max_dep_level + 1
            table_to_level[table] = level
            
            # Extend levels list if necessary
            while len(levels) <= level:
                levels.append([])
            
            levels[level].append(table)
        
        return levels
    
    def can_generate_parallel(self, table1: str, table2: str) -> bool:
        """
        Check if two tables can be generated in parallel.
        
        Tables can be generated in parallel if neither depends on the other
        (directly or indirectly).
        """
        # Check if table1 depends on table2
        def depends_on(source: str, target: str, visited: Set[str] = None) -> bool:
            if visited is None:
                visited = set()
            if source in visited:
                return False
            visited.add(source)
            
            deps = self.dependencies.get(source, set())
            if target in deps:
                return True
            return any(depends_on(dep, target, visited.copy()) for dep in deps)
        
        return not (depends_on(table1, table2) or depends_on(table2, table1))