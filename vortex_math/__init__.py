"""VORTEX metrics, isolated candidate (lazy metrics import for stdlib preview runtime)."""
__version__ = '6.0.0'
__all__ = ['metrics']


def __getattr__(name):
    if name == 'metrics':
        from . import metrics
        return metrics
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
