"""The keys of the other services. Here there are only their hashes."""

import os
import re
import secrets
from hashlib import sha256


def read_hashes(setting: str) -> tuple[str, ...]:
    """More than one, with commas, while a key is being changed."""
    text = os.getenv(setting, "")
    hashes = tuple(part.strip() for part in text.split(",") if part.strip())
    if not all(re.fullmatch(r"[0-9a-f]{64}", one) for one in hashes):
        # Without the text, which could be a key in the wrong place
        raise ValueError(f"{setting} is wrong. Use the hash of the key")
    return hashes


def is_known(hashes: tuple[str, ...], key: str) -> bool:
    """A hash like this is enough for keys that are long and random."""
    given, found = sha256(key.encode()).hexdigest(), False
    # Always all of them, so the time it takes says nothing
    for known in hashes:
        found |= secrets.compare_digest(given, known)
    return found
