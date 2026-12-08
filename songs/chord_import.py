"""Import chord-over-lyric ASCII sheets into FretFlow's inline chord format."""

from html import unescape
import re

from .chart import CHORD_NAME, TAB_LINE


SECTION = re.compile(r'^\[?(?:intro|verse|pre-chorus|chorus|bridge|instrumental|solo|outro)(?:\s+\d+)?\]?$', re.IGNORECASE)
BRACKETED_SECTION = re.compile(r'^\[((?:intro|verse|pre-chorus|chorus|bridge|instrumental|solo|outro)(?:\s+\d+)?)\]$', re.IGNORECASE)
INLINE_CHORD = re.compile(r'\[[A-G](?:#|b)?(?:maj7|sus2|sus4|add9|dim|aug|m7|m|7)?(?:/[A-G](?:#|b)?)?\]')


def _chords_on_line(line):
    """Return chord names with their original character columns, or None."""
    if '[' in line or ']' in line:
        return None
    tokens = list(re.finditer(r'\S+', line.expandtabs(4)))
    if not tokens:
        return None
    chords = []
    for token in tokens:
        name = token.group().strip('|').replace('♯', '#').replace('♭', 'b')
        if not name:
            continue
        if not CHORD_NAME.fullmatch(name):
            return None
        chords.append((token.start(), token.end(), name))
    return chords or None


def _merge_line(chords, lyric):
    lyric = lyric.expandtabs(4).rstrip()
    result = lyric.ljust(max(column for column, _, _ in chords))
    for point, _, name in reversed(chords):
        result = result[:point] + f'[{name}]' + result[point:]
    return result


def _inline_chord_line(line, chords):
    """Keep the original spaces on chord-only lines such as instrumentals."""
    line = line.expandtabs(4).rstrip()
    parts = []
    cursor = 0
    for start, end, name in chords:
        parts.extend((line[cursor:start], f'[{name}]'))
        cursor = end
    parts.append(line[cursor:])
    return ''.join(parts)


def convert_chord_over_lyrics(content):
    """Convert paired chord/lyric lines; leave other song sheets untouched."""
    copy_artifacts = any(entity in content.lower() for entity in ('&#x20;', '&#32;', '&nbsp;'))
    text = unescape(content).replace('\r\n', '\n').replace('\r', '\n')
    lines = text.split('\n')
    slash_lines = sum(bool(re.search(r'\\\s*$', line)) for line in lines)
    if copy_artifacts or (slash_lines >= 5 and slash_lines >= len(lines) / 2):
        lines = [re.sub(r'\\\s*$', '', line) for line in lines]

    result = []
    paired = 0
    index = 0
    while index < len(lines):
        line = lines[index]
        section = BRACKETED_SECTION.fullmatch(line.strip())
        if section:
            result.append(section.group(1))
            index += 1
            continue
        chords = _chords_on_line(line)
        if chords:
            following = lines[index + 1] if index + 1 < len(lines) else ''
            following_text = following.strip()
            if (following_text and not SECTION.fullmatch(following_text)
                    and not _chords_on_line(following) and not TAB_LINE.match(following)
                    and not INLINE_CHORD.search(following)):
                result.append(_merge_line(chords, following))
                paired += 1
                index += 2
                continue
            result.append(_inline_chord_line(line, chords))
        elif TAB_LINE.match(line):
            result.append(line)
        else:
            result.append(line.rstrip())
        index += 1

    if not paired:
        return content
    return '\n'.join(result).strip('\n')
