"""Parse source timestamps only when both a calendar date and clock are present."""

from datetime import datetime
import re


def parse_source_time(value):
    # fromisoformat also accepts dates, week dates and arbitrary separators.
    # Those forms must not invent a midnight clock for a source measurement.
    if not isinstance(value, str) or not re.match(r"\d{4}-\d{2}-\d{2}[Tt ]\d{2}:\d{2}", value):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None
