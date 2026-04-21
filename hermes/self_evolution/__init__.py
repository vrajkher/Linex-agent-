from .analyzer import SelfEvolutionAnalyzer, ExecutionStats
from .analyzer import analyzer  # singleton — do NOT name this 'analyzer' module-wide

__all__ = ["SelfEvolutionAnalyzer", "ExecutionStats", "analyzer"]
