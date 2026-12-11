from typing import Set

# In-memory blacklist. Fine for a single-process dev/demo deployment;
# swap for Redis (or a DB table) if this ever runs multi-process.
BLACKLISTED_TOKENS: Set[str] = set()


def blacklist_token(token: str) -> None:
    BLACKLISTED_TOKENS.add(token)


def is_token_blacklisted(token: str) -> bool:
    return token in BLACKLISTED_TOKENS
