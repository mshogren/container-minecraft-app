"""Prose for the schema, keyed by a stable id.

Only descriptions live here. Type names, field names and enum values are the
GraphQL protocol: they are written inline where they are used and never change,
so they are not messages and must never be translated.

The id is a contract. Do not reuse one, do not renumber, and do not delete one
and re-add it with a different meaning: translators key their work on it.
"""
import json
from functools import lru_cache
from pathlib import Path

# Inside the package on purpose: mutmut copies cma/ to a mutants directory and runs
# the tests there, so a catalog beside the package (api/messages/) would not exist
# in that copy and every mutant would fail to collect.
CATALOG = Path(__file__).parent / "locale" / "en.json"


@lru_cache
def catalog() -> dict[str, str]:
    """The catalog for the default locale, read once per process."""
    with CATALOG.open(encoding="utf-8") as handle:
        return json.load(handle)


def describe(message_id: str) -> str:
    """The text for an id, or an error naming the id if it is missing."""
    messages = catalog()
    if message_id not in messages:
        raise KeyError(f"no message {message_id!r} in {CATALOG}")
    return messages[message_id]
