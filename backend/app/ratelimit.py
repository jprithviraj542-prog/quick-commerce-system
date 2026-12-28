import time
from threading import Lock

from fastapi import HTTPException

# Stores the request times for each key, for example "login:127.0.0.1:test@example.com"
_hits = {}
_lock = Lock()
MAX_KEYS = 10_000


def check(key: str, limit: int, window: int):
    """Returns (True, 0) if the request is allowed.
    Returns (False, seconds_to_wait) if the limit is reached."""
    now = time.time()
    with _lock:
        if len(_hits) > MAX_KEYS:
            # Forget keys nobody has used lately, so memory cannot grow forever
            for old in [k for k, times in _hits.items() if now - times[-1] > 3600]:
                del _hits[old]

        # Keep only the requests made inside the last `window` seconds
        recent = [t for t in _hits.get(key, []) if now - t < window]
        if len(recent) >= limit:
            _hits[key] = recent
            return False, int(window - (now - recent[0])) + 1

        recent.append(now)
        _hits[key] = recent
        return True, 0


def enforce(key: str, limit: int, window: int, message: str):
    allowed, wait = check(key, limit, window)
    if not allowed:
        raise HTTPException(429, f"{message} Try again in {wait} seconds.", headers={"Retry-After": str(wait)})
