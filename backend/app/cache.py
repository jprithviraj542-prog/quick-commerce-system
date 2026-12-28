import time

# Stores each saved answer with the time it expires
_store = {}


def get(key):
    item = _store.get(key)
    if item is None:
        return None
    value, expires_at = item
    if time.time() > expires_at:
        _store.pop(key, None)
        return None
    return value


def set(key, value, ttl=30):
    if len(_store) > 1000:  # searches could otherwise fill the memory
        _store.clear()
    _store[key] = (value, time.time() + ttl)


def clear():
    _store.clear()
