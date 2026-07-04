from .base import DataStore, ConflictError
from .mock_store import MockStore


def create_store():
    from .. import config
    if config.STORE_BACKEND == 'sheets':
        from .sheets_store import SheetsStore
        return SheetsStore()
    return MockStore()


__all__ = ['DataStore', 'ConflictError', 'MockStore', 'create_store']
