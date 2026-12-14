"""Keep explicit clock times separate from dates and numeric measurements."""
import re
import unicodedata


_CLOCK = re.compile(
    r'(?<![\w.,/])(?:[+−-]\s*)?'
    r'(?:(\d+(?:\s*[.,/]\s*\d+)*)\s*(?:h|gi[oờ])'
    r'(?:\s*((?:[+−-]\s*)?\d+(?:\s*[.,/:]\s*\d+)*))?'
    r'|(\d+(?:\s*[.,/]\s*\d+)*)\s*:\s*'
    r'((?:[+−-]\s*)?\d+(?:\s*[.,/:]\s*\d+)*))\b'
    r'(?:\s+(?:(?:buổi|buoi)\s+)?(sáng|sang|trưa|trua|chiều|chieu|tối|toi|đêm|dem)\b)?', re.I)


def _plain(text):
    return ''.join(c for c in unicodedata.normalize('NFD',text.casefold()) if not unicodedata.combining(c)).replace('đ','d')


def relative_duration(text):
    """Keep the whole numeric token before normalization removes its punctuation."""
    matches = relative_durations(text)
    return matches[0] if matches else None


def relative_durations(text):
    """Retain every relative amount, rather than silently choosing the first."""
    return list(re.finditer(
        r'(?<![\w.,/+−-])([+−-]?\s*\d+(?:\s*[.,/]\s*\d+)*|mot|hai|ba)'
        r'\s+(gio|phut|ngay)\s+nua\b', _plain(text)))


def multiple_relative_durations(text):
    return len(relative_durations(text)) > 1


_NAMED_DATE = re.compile(
    r'\b(?:ngay kia|(?:ngay )?mai|hom nay|hom qua|'
    r'(?:sang|trua|chieu|toi|dem) nay|cuoi tuan(?: nay| toi)?|'
    r'(?:ngay|tuan|thang|nam) (?:sau|toi))\b')


def _date_text(text):
    # Plant names do not refer to tomorrow.
    return re.sub(r'\b(?:cay|hoa) mai\b', lambda match: ' ' * len(match[0]), _plain(text))


def _day_periods(text):
    # Keep accents so the pronoun "tôi" is not the period "tối".
    raw = unicodedata.normalize('NFC', text.casefold())
    periods = []
    for match in re.finditer(r'\b(?:sáng|sang|trưa|trua|chiều|chieu|tối|toi|đêm|dem)\b', raw):
        before, after = _plain(raw[:match.start()]), _plain(raw[match.end():])
        word = _plain(match[0])
        if word == 'sang' and re.search(r'\b(?:doi|chuyen|anh)\s*$', before):
            continue
        if ((word == 'sang' and re.match(r'\s+(?:tao|kien|trong)\b', after))
                or (word == 'toi' and re.match(r'\s+uu\b', after))
                or (word == 'chieu' and re.match(r'\s+(?:cao|dai|rong|sau|huong)\b', after))):
            continue
        if match[0] == 'toi':
            if (re.search(r'\b(?:ngay|tuan|thang|nam|sap)\s*$', before)
                    or re.match(r'\s+(?:xem|hoi|muon|can|dinh)\b', after)):
                continue  # "cuoi tuan toi" changes the date, not the period.
            if not (re.search(r'\b(?:buoi|ban|tu|den|va|hay|hoac)\s*$', before)
                    or re.match(r'\s+(?:mai|nay|ngay kia)\b', after)):
                continue  # Unaccented "toi xem ..." is a pronoun.
        periods.append(match)
    return periods


def _clockless_text(text):
    raw = unicodedata.normalize('NFC', text.casefold())
    for match in reversed(_matches(raw)):
        raw = raw[:match.start()] + ' ' + raw[match.end():]
    return raw


def time_choice_kind(text):
    """Identify requests that need one time choice before resolving context."""
    relatives = relative_durations(text)
    if len(relatives) > 1:
        return 'relative'
    dates = _NAMED_DATE.findall(_date_text(text))
    if len(dates) > 1:
        return 'date'
    periods = _day_periods(_clockless_text(text))
    if len(periods) > 1:
        return 'period'
    if relatives and (dates or periods or _matches(text)):
        return 'mixed'
    return None


def without_time_choices(text):
    """Remove recognized time choices to check the remaining follow-up words."""
    question = _clockless_text(text)
    for match in reversed(_day_periods(question)):
        question = question[:match.start()] + ' ' + question[match.end():]
    question = _plain(question)
    for match in reversed(relative_durations(question)):
        question = question[:match.start()] + ' ' + question[match.end():]
    return _NAMED_DATE.sub(' ', question)


def time_choice_references(text):
    """Keep unresolved time fragments when a follow-up changes only the reading."""
    raw = unicodedata.normalize('NFC', text.casefold())
    matches = (list(_NAMED_DATE.finditer(_date_text(raw))) + relative_durations(raw)
               + _matches(raw) + _day_periods(raw))
    spans = []
    for first, last in sorted((match.start(), match.end()) for match in matches):
        if spans and first <= spans[-1][1]:
            spans[-1] = (spans[-1][0], max(last, spans[-1][1]))
        else:
            spans.append((first, last))
    return ' hay '.join(raw[first:last] for first, last in spans)


def _matches(text):
    # Keep Vietnamese accents until the period is identified: tôi is not tối.
    raw=unicodedata.normalize('NFC',text.casefold())
    return [match for match in _CLOCK.finditer(raw)
            if not re.match(r'\s*nua\b',_plain(raw[match.end():]))]


def _match(text):
    matches=_matches(text)
    return matches[0] if len(matches)==1 else None


def multiple_clocks(text):
    return len(_matches(text))>1


def explicit_clock(text):
    match=_match(text)
    if not match:
        return None
    hour_text=match[1] if match[1] is not None else match[3]
    minute_text=(match[2] or '0') if match[1] is not None else match[4]
    if (not match[0][0].isdecimal()
            or not hour_text.isdecimal() or not 1<=len(hour_text)<=2
            or not minute_text.isdecimal() or not 1<=len(minute_text)<=2
            or (match[3] is not None and len(minute_text)!=2)):
        return None
    hour=int(hour_text)
    minute=int(minute_text)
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
    return bool(_matches(text)) and explicit_clock(text) is None


def without_clock(text):
    raw=unicodedata.normalize('NFC',text.casefold())
    matches=_matches(text)
    for match in reversed(matches):
        raw=raw[:match.start()]+' '+raw[match.end():]
    return _plain(raw) if matches else text


def clock_label(clock):
    return f'{clock[0]:02d}:{clock[1]:02d}'
