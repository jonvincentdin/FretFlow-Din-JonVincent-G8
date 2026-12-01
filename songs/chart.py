"""Turn a saved chord sheet into readable, safe template data.

The original text remains the source of truth in Song.content. Unknown markers
remain visible instead of being guessed as chords.
"""

import re


CHORD_MARKER = re.compile(r"\[([^\]\n]+)\]")
CHORD_NAME = re.compile(
    r"^[A-G](?:#|b)?"
    r"(?:(?:maj|min|dim|aug|sus2|sus4|sus|add(?:2|4|9|11|13)|m|M)?"
    r"(?:5|6|7|9|11|13)?(?:[#b](?:5|9|11|13))*)"
    r"(?:/[A-G](?:#|b)?)?$"
)
TAB_LINE = re.compile(r"^\s*(?:[eEADGB]|[1-6])\s*\|.*-", re.IGNORECASE)


def _chord_line(line):
    parts = []
    previous_end = 0
    chord = None
    for marker in CHORD_MARKER.finditer(line):
        name = marker.group(1)
        if not CHORD_NAME.fullmatch(name):
            continue
        text = line[previous_end:marker.start()]
        if chord is None:
            if text:
                parts.append({'chord': '', 'lyric': text})
        else:
            parts.append({'chord': chord, 'lyric': text})
        chord = name
        previous_end = marker.end()
    if chord is None:
        return None
    parts.append({'chord': chord, 'lyric': line[previous_end:]})
    return {'kind': 'chords', 'parts': parts}


def format_chart(content):
    """Return display blocks for bracketed chords, tab staves and other text."""
    blocks = []
    tab_lines = []

    def flush_tab():
        if tab_lines:
            blocks.append({'kind': 'tab', 'text': '\n'.join(tab_lines)})
            tab_lines.clear()

    for line in content.replace('\r\n', '\n').replace('\r', '\n').split('\n'):
        if TAB_LINE.match(line):
            tab_lines.append(line)
            continue
        flush_tab()
        if not line:
            blocks.append({'kind': 'blank'})
        else:
            blocks.append(_chord_line(line) or {'kind': 'text', 'text': line})
    flush_tab()
    return blocks
