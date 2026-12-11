"""Intake for one semicolon separated line per Difficulty curve event.

Intake is strict: a line has to carry exactly five well formed segments.
Anything else is dropped and accounted under a specific reason code, so the
rejected tally always explains itself.  Accepted records receive their id in
acceptance order starting at 0, and the note is normalised the same way on
every run, which keeps downstream serialisation byte stable.
"""

from __future__ import annotations

import re

from . import RANK, Meter

DELIM = ";"
FIELDS = 5
AT_MIN = 1600000000
AT_MAX = 1900000000
NOTE_MAX = 160
NUM_MIN = 1
NUM_MAX = 60

_AT = re.compile(r"[0-9]{10}\Z")
_ENTITY = re.compile(r"[a-z][a-z0-9._-]{2,31}")
_NUM = re.compile(r"[1-9][0-9]?")


def parse_lines(lines, meter=None):
    """Split raw lines into records.

    Returns ``(records, reasons)``.  ``reasons`` maps a short code to the
    number of lines dropped for it; each dropped line is booked under exactly
    one code.  Ids are assigned in acceptance order starting at 0.
    """
    meter = meter if meter is not None else Meter()
    records = []
    reasons = {}

    def reject(code):
        reasons[code] = reasons.get(code, 0) + 1

    for line in lines:
        meter.charge(1)
        if not isinstance(line, str):
            reject("bad_fields")
            continue
        parts = line.strip().split(DELIM)
        if len(parts) != FIELDS:
            reject("bad_fields")
            continue
        at_text, entity, num_text, tier, note = parts

        if not _AT.match(at_text):
            reject("bad_at")
            continue
        at = int(at_text)
        if not AT_MIN <= at <= AT_MAX:
            reject("bad_at")
            continue
        if not _ENTITY.fullmatch(entity):
            reject("bad_entity")
            continue
        if not _NUM.fullmatch(num_text):
            reject("bad_level")
            continue
        level = int(num_text)
        if not NUM_MIN <= level <= NUM_MAX:
            reject("bad_level")
            continue
        if tier not in RANK:
            reject("bad_tier")
            continue
        text = " ".join(note.split())
        if not text or len(text) > NOTE_MAX:
            reject("bad_note")
            continue

        records.append(
            {
                "id": len(records),
                "at": at,
                "player": entity,
                "level": level,
                "tier": tier,
                "note": text,
            }
        )
    return records, reasons
