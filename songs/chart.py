"""Turn a saved chord sheet into readable, safe template data.

The original text remains the source of truth in Song.content. Unknown markers
remain visible instead of being guessed as chords.
"""

import re


CHORD_MARKER = re.compile(r"\[([^\]\n]+)\]")
CHORD_NAME = re.compile(
    r"^[A-G](?:#|b)?"
    r"(?:maj7|sus2|sus4|add9|dim|aug|m7|m|7)?"
    r"(?:/[A-G](?:#|b)?)?$"
)
TAB_LINE = re.compile(r"^\s*([eEADGB])\s*\|.*$", re.IGNORECASE)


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
    block = {'kind': 'chords', 'parts': parts}
    if any(not CHORD_NAME.fullmatch(m[1]) for m in CHORD_MARKER.finditer(line)):
        block['warning'] = True
    return block


def format_chart(content):
    """Return display blocks for bracketed chords, tab staves and other text."""
    blocks = []
    tab_lines = []

    def flush_tab():
        if tab_lines:
            labels = [TAB_LINE.match(line)[1] for line in tab_lines]
            if len(labels) == 6 and labels == ['e', 'B', 'G', 'D', 'A', 'E']:
                blocks.append({'kind': 'tab', 'text': '\n'.join(tab_lines)})
            else:
                blocks.append({'kind': 'text', 'text': '\n'.join(tab_lines), 'warning': True})
            tab_lines.clear()

    for line in content.replace('\r\n', '\n').replace('\r', '\n').split('\n'):
        if TAB_LINE.match(line):
            tab_lines.append(line)
            continue
        flush_tab()
        if not line:
            blocks.append({'kind': 'blank'})
        else:
            block = _chord_line(line) or {'kind': 'text', 'text': line}
            if block['kind'] == 'text' and any(not CHORD_NAME.fullmatch(m[1]) for m in CHORD_MARKER.finditer(line)):
                block['warning'] = True
            blocks.append(block)
    flush_tab()
    return blocks
