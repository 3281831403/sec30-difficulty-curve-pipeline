"""Condition checks and hit assembly.

A condition carries an entity, a ladder floor, a starting timestamp and a
limit.  Validation is exhaustive: every field is type and range checked, the
key set is closed, and a refused condition never touches the meter, the cache
or the run counters.

Assembly walks the postings of the one named entity.  Postings are already
newest first, so rows are examined in output order: the floor is applied
before the limit, and the walk stops as soon as either the limit is filled or
a row is older than the ``since`` horizon, because every row after it is
older still.
"""

from __future__ import annotations

import re

from . import ENTITY_KEY, FLOOR_KEY, LIMIT_MAX, PHASES, POSITIONAL, RANK, Meter

_ENTITY = re.compile(r"[a-z][a-z0-9._-]{2,31}")
_SPEC_KEYS = frozenset((ENTITY_KEY, FLOOR_KEY, "since", "limit"))


def validate(spec):
    """Return ``(ok, reason)`` for a condition."""
    if not isinstance(spec, dict):
        return False, "bad_spec"
    if frozenset(spec) != _SPEC_KEYS:
        return False, "bad_spec"
    entity = spec.get(ENTITY_KEY)
    if not isinstance(entity, str) or not _ENTITY.fullmatch(entity):
        return False, "bad_player"
    floor = spec.get(FLOOR_KEY)
    if not isinstance(floor, str) or floor not in RANK:
        return False, "bad_tier"
    since = spec.get("since")
    if isinstance(since, bool) or not isinstance(since, int):
        return False, "bad_since"
    limit = spec.get("limit")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= LIMIT_MAX:
        return False, "bad_limit"
    return True, ""


def _hit(record):
    return {name: record[name] for name in POSITIONAL}


def _cache_key(spec):
    return (
        spec[ENTITY_KEY],
        spec[FLOOR_KEY],
        spec["since"],
        spec["limit"],
    )


def run(index, cache, spec, meter=None):
    """Assemble the hits for an already validated condition."""
    meter = meter if meter is not None else Meter()
    key = _cache_key(spec)
    cached = cache.get(key)
    if cached is not None:
        return cached

    entity = spec[ENTITY_KEY]
    floor_rank = RANK[spec[FLOOR_KEY]]
    since = spec["since"]
    limit = spec["limit"]
    records = index["records"]
    hits = []
    for identifier in index["postings"].get(entity, ()):  # unknown entity costs nothing
        record = records[identifier]
        meter.charge(1)
        if record["at"] < since:
            break
        if RANK[record["tier"]] >= floor_rank:
            hits.append(_hit(record))
            if len(hits) == limit:
                break
    cache.put(key, hits)
    return hits
