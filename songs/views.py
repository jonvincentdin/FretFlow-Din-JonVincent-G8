from functools import wraps
from itertools import groupby

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import BooleanField, Case, Q, Value, When
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .forms import ChordDiagramForm, PresetSongForm, SongForm
from .models import ChordDiagram, PresetSong, Song
from .music import capo_suggestions, shift_note, transpose_chart

SYSTEM_DIAGRAMS = {
    # Open majors & minors
    'C': [-1, 3, 2, 0, 1, 0], 'A': [-1, 0, 2, 2, 2, 0],
    'G': [3, 2, 0, 0, 0, 3], 'E': [0, 2, 2, 1, 0, 0],
    'D': [-1, -1, 0, 2, 3, 2], 'Am': [-1, 0, 2, 2, 1, 0],
    'Em': [0, 2, 2, 0, 0, 0], 'Dm': [-1, -1, 0, 2, 3, 1],
    # Common barre majors & minors
    'F': [1, 3, 3, 2, 1, 1], 'B': [-1, 2, 4, 4, 4, 2],
    'Bb': [-1, 1, 3, 3, 3, 1], 'Bm': [-1, 2, 4, 4, 3, 2],
    'Cm': [-1, 3, 5, 5, 4, 3], 'C#m': [-1, 4, 6, 6, 5, 4],
    'F#': [2, 4, 4, 3, 2, 2], 'F#m': [2, 4, 4, 2, 2, 2],
    'Fm': [1, 3, 3, 1, 1, 1], 'Gm': [3, 5, 5, 3, 3, 3],
    'Bbm': [-1, 1, 3, 3, 2, 1], 'Ab': [4, 6, 6, 5, 4, 4],
    'Db': [-1, 4, 6, 6, 6, 4], 'Eb': [-1, 6, 8, 8, 8, 6],
    # Dominant 7th, Major 7th & Minor 7th
    'C7': [-1, 3, 2, 3, 1, 0], 'D7': [-1, -1, 0, 2, 1, 2],
    'E7': [0, 2, 0, 1, 0, 0], 'G7': [3, 2, 0, 0, 0, 1],
    'A7': [-1, 0, 2, 0, 2, 0], 'B7': [-1, 2, 1, 2, 0, 2],
    'F#7': [2, 4, 2, 3, 2, 2],
    'Cmaj7': [-1, 3, 2, 0, 0, 0], 'Fmaj7': [-1, -1, 3, 2, 1, 0],
    'Gmaj7': [3, 2, 0, 0, 0, 2], 'Amaj7': [-1, 0, 2, 1, 2, 0],
    'Dmaj7': [-1, -1, 0, 2, 2, 2],
    'Am7': [-1, 0, 2, 0, 1, 0], 'Dm7': [-1, -1, 0, 2, 1, 1],
    'Em7': [0, 2, 2, 0, 3, 0],
    # Suspended, Add9 & Slash chords
    'Asus2': [-1, 0, 2, 2, 0, 0], 'Asus4': [-1, 0, 2, 2, 3, 0],
    'Dsus2': [-1, -1, 0, 2, 3, 0], 'Dsus4': [-1, -1, 0, 2, 3, 3],
    'Esus4': [0, 2, 2, 2, 0, 0], 'Cadd9': [-1, 3, 2, 0, 3, 3],
    'D/F#': [2, 0, 0, 2, 3, 2], 'E/G#': [4, 2, 2, 1, 0, 0],
    'G/B': [-1, 2, 0, 0, 3, 3], 'C/G': [3, 3, 2, 0, 1, 0],
}

SYSTEM_FINGERS = {
    'C': [0, 3, 2, 0, 1, 0], 'A': [0, 0, 1, 2, 3, 0],
    'G': [2, 1, 0, 0, 0, 3], 'E': [0, 2, 3, 1, 0, 0],
    'D': [0, 0, 0, 1, 3, 2], 'Am': [0, 0, 2, 3, 1, 0],
    'Em': [0, 2, 3, 0, 0, 0], 'Dm': [0, 0, 0, 2, 3, 1],
    'F': [1, 3, 4, 2, 1, 1], 'B': [0, 1, 2, 3, 4, 1],
    'Bb': [0, 1, 2, 3, 4, 1], 'Bm': [0, 1, 3, 4, 2, 1],
    'Cm': [0, 1, 3, 4, 2, 1], 'C#m': [0, 1, 3, 4, 2, 1],
    'F#': [1, 3, 4, 2, 1, 1], 'F#m': [1, 3, 4, 1, 1, 1],
    'Fm': [1, 3, 4, 1, 1, 1], 'Gm': [1, 3, 4, 1, 1, 1],
    'Bbm': [0, 1, 3, 4, 2, 1], 'Ab': [1, 3, 4, 2, 1, 1],
    'Db': [0, 1, 2, 3, 4, 1], 'Eb': [0, 1, 2, 3, 4, 1],
    'C7': [0, 3, 2, 4, 1, 0], 'D7': [0, 0, 0, 2, 1, 3],
    'E7': [0, 2, 0, 1, 0, 0], 'G7': [3, 2, 0, 0, 0, 1],
    'A7': [0, 0, 2, 0, 3, 0], 'B7': [0, 2, 1, 3, 0, 4],
    'F#7': [1, 3, 1, 2, 1, 1],
    'Cmaj7': [0, 3, 2, 0, 0, 0], 'Fmaj7': [0, 0, 3, 2, 1, 0],
    'Gmaj7': [3, 2, 0, 0, 0, 1], 'Amaj7': [0, 0, 2, 1, 3, 0],
    'Dmaj7': [0, 0, 0, 1, 2, 3],
    'Am7': [0, 0, 2, 0, 1, 0], 'Dm7': [0, 0, 0, 2, 1, 1],
    'Em7': [0, 1, 2, 0, 3, 0],
    'Asus2': [0, 0, 1, 2, 0, 0], 'Asus4': [0, 0, 1, 2, 3, 0],
    'Dsus2': [0, 0, 0, 1, 3, 0], 'Dsus4': [0, 0, 0, 1, 2, 3],
    'Esus4': [0, 1, 2, 3, 0, 0], 'Cadd9': [0, 2, 1, 0, 3, 4],
    'D/F#': [1, 0, 0, 2, 4, 3], 'E/G#': [4, 2, 3, 1, 0, 0],
    'G/B': [0, 1, 0, 0, 3, 4], 'C/G': [3, 4, 2, 0, 1, 0],
}

SYSTEM_BARRES = {
    'F': (1, 1, 6), 'B': (2, 2, 6), 'Bb': (1, 2, 6), 'Bm': (2, 2, 6),
    'Cm': (3, 2, 6), 'C#m': (4, 2, 6), 'F#': (2, 1, 6), 'F#m': (2, 1, 6),
    'Fm': (1, 1, 6), 'Gm': (3, 1, 6), 'Bbm': (1, 2, 6), 'Ab': (4, 1, 6),
    'Db': (4, 2, 6), 'Eb': (6, 2, 6), 'F#7': (2, 1, 6), 'Dm7': (1, 5, 6),
}


def _system_diagram_entry(chord):
    entry = {
        'name': 'Standard',
        'strings': SYSTEM_DIAGRAMS[chord],
        'fingers': SYSTEM_FINGERS[chord],
    }
    if chord in SYSTEM_BARRES:
        entry['barre_fret'], entry['barre_from'], entry['barre_to'] = SYSTEM_BARRES[chord]
    return entry


def chord_diagrams_for(owner):
    custom = list(ChordDiagram.objects.filter(owner=owner).values(
        'id', 'chord', 'name', 'strings', 'fingers',
        'barre_fret', 'barre_from', 'barre_to',
    ))
    diagrams = {name: [_system_diagram_entry(name)] for name in SYSTEM_DIAGRAMS}
    for diagram in custom:
        diagrams.setdefault(diagram.pop('chord'), []).append(diagram)
    return diagrams


def _bounded_integer(raw, minimum, maximum, default):
    try:
        number = int(raw)
    except (TypeError, ValueError):
        return default
    return number if minimum <= number <= maximum else default


def member_required(view):
    @login_required
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if request.user.is_staff:
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapped


def staff_required(view):
    @login_required
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_staff:
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapped


@member_required
@require_http_methods(['GET'])
def song_list(request):
    query = request.GET.get('q', '').strip()[:200]
    songs = Song.objects.filter(owner=request.user).defer('content').annotate(
        has_chart=Case(When(content='', then=Value(False)), default=Value(True), output_field=BooleanField()),
    )
    if query:
        songs = songs.filter(Q(title__icontains=query) | Q(artist__icontains=query))
    page = Paginator(songs, 20).get_page(request.GET.get('page'))
    return render(request, 'songs/song_list.html', {'page_obj': page, 'query': query})


@member_required
@require_http_methods(['GET'])
def song_catalog(request):
    entries = list(PresetSong.objects.filter(is_published=True).order_by('artist', 'title', 'pk'))
    owned = {
        (title.casefold(), artist.casefold()): {'id': pk, 'needs_chords': needs_chords}
        for pk, title, artist, needs_chords in Song.objects.filter(owner=request.user).annotate(needs_chords=Case(
            When(content='', then=Value(True)), default=Value(False), output_field=BooleanField(),
        )).values_list('pk', 'title', 'artist', 'needs_chords')
    }
    groups = [
        {
            'artist': artist,
            'songs': [
                {'entry': entry, 'saved': owned.get((entry.title.casefold(), entry.artist.casefold()))}
                for entry in artist_entries
            ],
        }
        for artist, artist_entries in groupby(entries, key=lambda entry: entry.artist)
    ]
    return render(request, 'songs/song_catalog.html', {'catalog_groups': groups})


@member_required
@require_http_methods(['POST'])
def catalog_add(request, slug):
    entry = get_object_or_404(PresetSong, slug=slug, is_published=True)
    existing = Song.objects.filter(owner=request.user, title__iexact=entry.title, artist__iexact=entry.artist).first()
    if existing:
        if not existing.content:
            existing.content = entry.content
            existing.original_key = entry.original_key
            existing.tempo_bpm = entry.tempo_bpm
            existing.duration_seconds = entry.duration_seconds
            existing.save(update_fields=['content', 'original_key', 'tempo_bpm', 'duration_seconds', 'updated_at'])
            messages.success(request, 'The preset sheet was added to your song.')
        else:
            messages.info(request, 'This song is already in your library.')
        return redirect(existing)
    song = Song.objects.create(
        owner=request.user, title=entry.title, artist=entry.artist,
        original_key=entry.original_key, tempo_bpm=entry.tempo_bpm,
        duration_seconds=entry.duration_seconds, content=entry.content,
    )
    messages.success(request, 'Preset song added to your library. Your copy is ready to edit.')
    return redirect(song)


@staff_required
@require_http_methods(['GET'])
def admin_preset_list(request):
    query = request.GET.get('q', '').strip()[:150]
    presets = PresetSong.objects.defer('content')
    if query:
        presets = presets.filter(Q(title__icontains=query) | Q(artist__icontains=query))
    page = Paginator(presets, 25).get_page(request.GET.get('page'))
    return render(request, 'songs/admin_preset_list.html', {
        'page_obj': page, 'query': query,
        'preset_count': PresetSong.objects.count(),
        'published_count': PresetSong.objects.filter(is_published=True).count(),
    })


@staff_required
@require_http_methods(['GET', 'POST'])
def admin_preset_create(request):
    form = PresetSongForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        preset = form.save()
        messages.success(request, 'Preset song added. Members can find it when it is published.')
        return redirect(preset)
    input_mode = request.POST.get('sheet_input_mode') if request.method == 'POST' else 'ascii'
    return render(request, 'songs/song_form.html', {
        'form': form, 'is_preset_admin': True,
        'input_mode': input_mode if input_mode in ('visual', 'ascii') else 'ascii',
    })


@staff_required
@require_http_methods(['GET', 'POST'])
def admin_preset_edit(request, pk):
    preset = get_object_or_404(PresetSong, pk=pk)
    form = PresetSongForm(request.POST if request.method == 'POST' else None, instance=preset)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Preset song saved. Future imports will use this version.')
        return redirect(preset)
    input_mode = request.POST.get('sheet_input_mode') if request.method == 'POST' else 'ascii'
    return render(request, 'songs/song_form.html', {
        'form': form, 'song': preset, 'is_preset_admin': True,
        'input_mode': input_mode if input_mode in ('visual', 'ascii') else 'ascii',
    })


@member_required
@require_http_methods(['GET', 'POST'])
def song_create(request):
    form = SongForm(request.POST if request.method == 'POST' else None)
    form.instance.owner = request.user
    if request.method == 'POST' and form.is_valid():
        song = form.save()
        messages.success(request, 'Your song has been saved.')
        return redirect(song)
    input_mode = request.POST.get('sheet_input_mode') if request.method == 'POST' else 'visual'
    return render(request, 'songs/song_form.html', {'form': form, 'input_mode': input_mode if input_mode in ('visual', 'ascii') else 'visual'})


@member_required
@require_http_methods(['GET'])
def song_detail(request, pk):
    song = get_object_or_404(Song, owner=request.user, pk=pk)
    catalog_entry = PresetSong.objects.filter(
        is_published=True, title__iexact=song.title, artist__iexact=song.artist,
    ).first() if not song.content else None
    offset = _bounded_integer(request.GET.get('shift'), -11, 11, 0)
    capo = _bounded_integer(request.GET.get('capo'), 0, 12, 0)
    suggestions = capo_suggestions(song.content, offset, request.user.preferred_accidentals)
    highlighted_frets = [item['fret'] for item in suggestions if item['fret'] != 0]
    other_frets = [fret for fret in range(1, 13) if fret not in highlighted_frets]
    diagrams = chord_diagrams_for(request.user)
    return render(request, 'songs/song_detail.html', {
        'song': song, 'chart_blocks': transpose_chart(song.content, offset, capo, request.user.preferred_accidentals),
        'offset': offset,
        'shift_label': 'Original' if offset == 0 else f'{offset:+d} semitone{"s" if abs(offset) != 1 else ""}',
        'capo': capo, 'capo_options': range(13),
        'highlighted_capo_frets': highlighted_frets, 'other_capo_frets': other_frets,
        'scroll_bpm': song.tempo_bpm or request.user.default_bpm,
        'diagrams': diagrams,
        'catalog_entry': catalog_entry,
    })


@member_required
@require_http_methods(['GET'])
def song_stage(request, pk):
    song = get_object_or_404(Song, owner=request.user, pk=pk)
    if not song.content:
        messages.error(request, 'Add a chart before playing this song in Stage View.')
        return redirect(song)
    offset = _bounded_integer(request.GET.get('shift'), -11, 11, 0)
    capo = _bounded_integer(request.GET.get('capo'), 0, 12, 0)
    return render(request, 'songs/song_stage.html', {
        'song': song,
        'offset': offset,
        'capo': capo,
        'sounding_key': shift_note(song.original_key, offset, request.user.preferred_accidentals),
        'chart_blocks': transpose_chart(song.content, offset, capo, request.user.preferred_accidentals),
        'scroll_bpm': song.tempo_bpm or request.user.default_bpm,
        'diagrams': chord_diagrams_for(request.user),
    })


@member_required
@require_http_methods(['GET', 'POST'])
def song_edit(request, pk):
    song = get_object_or_404(Song, owner=request.user, pk=pk)
    draft = not song.content
    form = SongForm(
        request.POST if request.method == 'POST' else None,
        instance=song,
        initial={'original_key': ''} if draft and request.method == 'GET' else None,
    )
    if draft:
        form.fields['original_key'].choices = [('', 'Choose a key'), *Song.KEYS]
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Your changes have been saved.')
        return redirect(song)
    input_mode = request.POST.get('sheet_input_mode') if request.method == 'POST' else 'visual'
    return render(request, 'songs/song_form.html', {
        'form': form, 'song': song,
        'input_mode': input_mode if input_mode in ('visual', 'ascii') else 'visual',
    })


@member_required
@require_http_methods(['GET', 'POST'])
def song_delete(request, pk):
    song = get_object_or_404(Song, owner=request.user, pk=pk)
    if request.method == 'POST':
        song.delete()
        messages.success(request, 'Your song has been deleted.')
        return redirect('songs:list')
    return render(request, 'songs/song_confirm_delete.html', {'song': song})


@member_required
@require_http_methods(['GET', 'POST'])
def diagram_list(request):
    form = ChordDiagramForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        if ChordDiagram.objects.filter(owner=request.user).count() >= 50:
            form.add_error(None, 'You can save up to 50 custom diagrams.')
        else:
            diagram = form.save(commit=False)
            diagram.owner = request.user
            try:
                with transaction.atomic():
                    diagram.save()
            except IntegrityError:
                form.add_error('name', 'You already have a voicing with this name for that chord.')
            else:
                messages.success(request, 'Your chord diagram has been saved.')
                return redirect('songs:diagrams')
    diagrams = list(ChordDiagram.objects.filter(owner=request.user).order_by('chord', 'name'))
    presets = [
        {'chord': chord, **_system_diagram_entry(chord), 'name': 'Barre shape' if chord in SYSTEM_BARRES else 'Open shape'}
        for chord in SYSTEM_DIAGRAMS
    ]
    saved = [
        {'chord': item.chord, 'name': item.name, 'strings': item.strings,
         'fingers': item.fingers, 'barre_fret': item.barre_fret,
         'barre_from': item.barre_from, 'barre_to': item.barre_to}
        for item in diagrams
    ]
    return render(request, 'songs/diagram_list.html', {
        'form': form, 'diagrams': diagrams, 'presets': presets,
        'diagram_data': {'presets': presets, 'saved': saved},
    })


@member_required
@require_http_methods(['POST'])
def diagram_delete(request, pk):
    diagram = get_object_or_404(ChordDiagram, owner=request.user, pk=pk)
    diagram.delete()
    messages.success(request, 'Chord diagram deleted.')
    return redirect('songs:diagrams')
