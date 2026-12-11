"""Run summary.

The summary is the only thing most operators look at, so it stays small and
flat: eleven counters covering intake, requests and cache behaviour.  It is
rendered with a readable layout because it is pasted into incident tickets.
Nothing wall clock dependent is read, so identical states always render
identical text.
"""

from __future__ import annotations

import json

from . import VERSION


def build(state):
    """Collect the counters for a run."""
    stats = state["stats"]
    cache = state["cache"]
    records = state["records"]
    reasons = dict(sorted(stats.get("reject_reasons", {}).items()))
    return {
        "accepted": int(stats.get("accepted", 0)),
        "rejected": int(stats.get("rejected", 0)),
        "reject_reasons": reasons,
        "records": len(records),
        "keys": cache.keys(),
        "requests": int(stats.get("requests", 0)),
        "hits": int(stats.get("hits", 0)),
        "cache_hits": int(cache.hits),
        "cache_misses": int(cache.misses),
        "largest_level": max((record["level"] for record in records), default=0),
        "version": VERSION,
    }


def render(report):
    """Render a summary as text."""
    return json.dumps(report, indent=1, sort_keys=True)
