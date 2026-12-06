"""Pure functions for readable transposed chord sheets and capo suggestions."""

from collections import Counter
import re

from .chart import CHORD_MARKER, CHORD_NAME, format_chart

SHARPS = ('C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B')
FLATS = ('C', 'Db', 'D', 'Eb', 'E', 'F', 'Gb', 'G', 'Ab', 'A', 'Bb', 'B')
NOTE_INDEX = {note: i for names in (SHARPS, FLATS) for i, note in enumerate(names)}
CHORD_PARTS = re.compile(r'^([A-G](?:#|b)?)(.*?)(?:/([A-G](?:#|b)?))?$')
OPEN_SHAPES = {'C', 'A', 'G', 'E', 'D', 'Am', 'Em', 'Dm'}


def shift_note(note, offset, accidentals='sharps'):
    return (FLATS if accidentals == 'flats' else SHARPS)[(NOTE_INDEX[note] + offset) % 12]


def shift_chord(chord, offset, accidentals='sharps'):
    if not CHORD_NAME.fullmatch(chord):
        return chord
    root, quality, bass = CHORD_PARTS.fullmatch(chord).groups()
    result = shift_note(root, offset, accidentals) + quality
    return result + ('/' + shift_note(bass, offset, accidentals) if bass else '')


def transpose_chart(content, offset, capo, accidentals='sharps'):
    """Return display blocks, leaving the saved text and unknown markers intact."""
    sounding = CHORD_MARKER.sub(
        lambda match: '[' + shift_chord(match[1], offset, accidentals) + ']' if CHORD_NAME.fullmatch(match[1]) else match[0],
        content,
    )
    shapes = CHORD_MARKER.sub(
        lambda match: '[' + shift_chord(match[1], -capo, accidentals) + ']' if CHORD_NAME.fullmatch(match[1]) else match[0],
        sounding,
    )
    return format_chart(shapes)


def capo_suggestions(content, offset=0, accidentals='sharps'):
    chords = Counter(shift_chord(match[1], offset, accidentals) for match in CHORD_MARKER.finditer(content) if CHORD_NAME.fullmatch(match[1]))
    ranked = []
    for fret in range(8):
        score = sum(count for chord, count in chords.items() if shift_chord(chord, -fret, accidentals) in OPEN_SHAPES)
        ranked.append({'fret': fret, 'score': score})
    return sorted(ranked, key=lambda row: (-row['score'], row['fret']))[:3]
