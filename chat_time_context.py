"""Keep explicit clock times separate from dates and numeric measurements."""
import re
import unicodedata


_CLOCK = re.compile(
    r'\b(?:(\d{1,2})\s*(?:h|gi[oờ])(?:\s*(\d{1,2}))?|(\d{1,2}):(\d{2}))\b'
    r'(?:\s+(?:(?:buổi|buoi)\s+)?(sáng|sang|trưa|trua|chiều|chieu|tối|toi|đêm|dem)\b)?', re.I)


def _plain(text):
    return ''.join(c for c in unicodedata.normalize('NFD',text.casefold()) if not unicodedata.combining(c)).replace('đ','d')


def relative_duration(text):
    """Keep the whole numeric token before normalization removes its punctuation."""
    return re.search(
        r'(?<![\w.,/+−-])([+−-]?\s*\d+(?:\s*[.,/]\s*\d+)*|mot|hai|ba)'
        r'\s+(gio|phut|ngay)\s+nua\b', _plain(text))


def _match(text):
    # Keep Vietnamese accents until the period is identified: tôi is not tối.
    raw=unicodedata.normalize('NFC',text.casefold())
    match=_CLOCK.search(raw)
    if match and not re.match(r'\s*nua\b',_plain(raw[match.end():])):
        return match
    return None


def explicit_clock(text):
    match=_match(text)
    if not match:
        return None
    hour=int(match[1] if match[1] is not None else match[3])
    minute=int((match[2] or '0') if match[1] is not None else match[4])
    if not (0<=hour<24 and 0<=minute<60):
        return None
    period=_plain(match[5]) if match[5] else None
    if 1<=hour<12 and (period in {'chieu','toi'}
                      or (period=='trua' and hour<6)
                      or (period=='dem' and hour>=6)):
        hour+=12
    elif hour==12 and period in {'sang','dem'}:
        hour=0
    return hour,minute


def invalid_clock(text):
    return _match(text) is not None and explicit_clock(text) is None


def without_clock(text):
    raw=unicodedata.normalize('NFC',text.casefold())
    match=_match(text)
    return _plain(raw[:match.start()]+' '+raw[match.end():]) if match else text


def clock_label(clock):
    return f'{clock[0]:02d}:{clock[1]:02d}'
