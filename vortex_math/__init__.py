"""VORTEX metrics, isolated candidate.

Keep package import cheap: website helpers only need `_core.player`, and the
published FPL Data tables do not require the numerical engine at request time.
"""
__version__ = '6.0.0'
__all__ = ['metrics']


def __getattr__(name):
    if name == 'metrics':
        import importlib
        module = importlib.import_module('.metrics', __name__)
        globals()['metrics'] = module
        return module
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')
