"""Lookup structures over accepted records.

Postings are filed under the entity and kept newest first, so a condition only
touches the rows of the one entity it names and stops as soon as the limit is
filled or the ``since`` horizon is crossed.  Every tier has a numeric rank so
a floor question never compares strings.

Serialisation is a compact, deterministic binary layout.  Nothing wall clock
dependent is written, so the same structures always produce the same bytes
and one re-serialisation of a deserialised payload is byte identical.

One unit is charged per record filed.
"""

from __future__ import annotations

import struct

from . import ENTITY_KEY, PHASES, PHASE_KEY, Meter

_MAGIC = b"CRV3"
_VERSION = 3
_HEADER = struct.Struct(">4sHH")
_ENTITY_HEADER = struct.Struct(">H")
_ENTITY_NAME = struct.Struct(">B")
_TIER_HEADER = struct.Struct(">B")
_RECORD = struct.Struct(">IIiBBH")
_NOTE_LEN = struct.Struct(">H")

_RANK = {name: position for position, name in enumerate(PHASES)}


def rank_of(name):
    """Numeric rank for a ladder name; unknown names sort with the lowest one."""
    return _RANK.get(name, 0)


def _structure(records, postings):
    return {
        "records": [dict(record) for record in records],
        "postings": {name: list(ids) for name, ids in postings.items()},
    }


def build(records, meter=None):
    """Build the lookup structures; one unit is charged per record filed."""
    meter = meter if meter is not None else Meter()
    postings = {}
    for record in records:
        meter.charge(1)
        postings.setdefault(record[ENTITY_KEY], []).append(record["id"])
    for ids in postings.values():
        ids.sort(key=lambda identifier: (-records[identifier]["at"], identifier))
    return _structure(records, postings)


def serialize(index):
    """Write the lookup structures out as deterministic compact bytes."""
    records = index["records"]
    entities = sorted(index["postings"])
    entity_slot = {entity: position for position, entity in enumerate(entities)}
    tiers = list(PHASES)
    chunks = [_HEADER.pack(_MAGIC, _VERSION, len(entities))]

    chunks.append(_TIER_HEADER.pack(len(tiers)))
    for tier in tiers:
        encoded = tier.encode("utf-8")
        chunks.append(_ENTITY_NAME.pack(len(encoded)))
        chunks.append(encoded)

    for entity in entities:
        encoded = entity.encode("utf-8")
        chunks.append(_ENTITY_HEADER.pack(len(encoded)))
        chunks.append(encoded)

    for record in records:
        note = record["note"].encode("utf-8")
        chunks.append(
            _RECORD.pack(
                record["id"],
                record["at"],
                record["level"],
                entity_slot[record[ENTITY_KEY]],
                _RANK[record[PHASE_KEY]],
                len(note),
            )
        )
        chunks.append(note)
    return b"".join(chunks)


def deserialize(data):
    """Rebuild lookup structures from :func:`serialize` output."""
    if not isinstance(data, (bytes, bytearray)):
        raise ValueError("unknown payload")
    view = memoryview(data)
    offset = 0
    header_size = _HEADER.size
    if len(view) < header_size:
        raise ValueError("unknown payload")
    magic, version, entity_count = _HEADER.unpack(view[:header_size])
    if magic != _MAGIC or version != _VERSION:
        raise ValueError("unknown payload")
    offset = header_size

    (tier_count,) = _TIER_HEADER.unpack(view[offset:offset + _TIER_HEADER.size])
    offset += _TIER_HEADER.size
    tiers = []
    for _ in range(tier_count):
        (size,) = _ENTITY_NAME.unpack(view[offset:offset + _ENTITY_NAME.size])
        offset += _ENTITY_NAME.size
        tiers.append(bytes(view[offset:offset + size]).decode("utf-8"))
        offset += size
    if any(tier not in _RANK for tier in tiers):
        raise ValueError("unknown payload")

    entities = []
    for _ in range(entity_count):
        (size,) = _ENTITY_HEADER.unpack(view[offset:offset + _ENTITY_HEADER.size])
        offset += _ENTITY_HEADER.size
        entities.append(bytes(view[offset:offset + size]).decode("utf-8"))
        offset += size

    records = []
    record_size = _RECORD.size
    while offset < len(view):
        if len(view) - offset < record_size:
            raise ValueError("truncated payload")
        identifier, at, level, entity_slot, tier_slot, note_len = _RECORD.unpack(
            view[offset:offset + record_size]
        )
        offset += record_size
        if entity_slot >= len(entities) or tier_slot >= len(tiers):
            raise ValueError("unknown payload")
        if len(view) - offset < note_len:
            raise ValueError("truncated payload")
        note = bytes(view[offset:offset + note_len]).decode("utf-8")
        offset += note_len
        records.append(
            {
                "id": identifier,
                "at": at,
                "player": entities[entity_slot],
                "level": level,
                "tier": tiers[tier_slot],
                "note": note,
            }
        )

    records.sort(key=lambda record: record["id"])
    for position, record in enumerate(records):
        if record["id"] != position:
            raise ValueError("unknown payload")
    postings = {entity: [] for entity in entities}
    for record in records:
        postings[record[ENTITY_KEY]].append(record["id"])
    for ids in postings.values():
        ids.sort(key=lambda identifier: (-records[identifier]["at"], identifier))
    return _structure(records, postings)
