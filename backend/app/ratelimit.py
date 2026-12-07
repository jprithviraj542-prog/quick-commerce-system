import time

# Stores the request times for each key, for example "login:127.0.0.1:test@example.com"
_hits = {}


def check(key: str, limit: int, window: int):
    """Returns (True, 0) if the request is allowed.
    Returns (False, seconds_to_wait) if the limit is reached."""
    now = time.time()

    # Keep only the requests made inside the last `window` seconds
    recent = [t for t in _hits.get(key, []) if now - t < window]

    if len(recent) >= limit:
        _hits[key] = recent
        wait = int(window - (now - recent[0])) + 1
        return False, wait

    recent.append(now)
    _hits[key] = recent
    return True, 0