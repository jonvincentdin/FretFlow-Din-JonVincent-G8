from django import forms

from .models import ChordDiagram, PresetSong, Song
from .chart import CHORD_NAME
from .chord_import import convert_chord_over_lyrics


class SongForm(forms.ModelForm):
    content = forms.CharField(
        label='Song sheet', max_length=50000, strip=False,
        widget=forms.Textarea(attrs={
            'rows': 18, 'spellcheck': 'false', 'wrap': 'off',
            'class': 'song-editor',
        }),
        help_text='Paste inline [C] chords, chord lines above lyrics, or six-line guitar tabs. Chord lines convert when you save. Up to 50,000 characters.',
    )

    class Meta:
        model = Song
        fields = ('title', 'artist', 'original_key', 'tempo_bpm', 'duration_seconds', 'content')
        labels = {'artist': 'Artist (optional)', 'tempo_bpm': 'Tempo (BPM)', 'duration_seconds': 'Duration (seconds)'}
        widgets = {'tempo_bpm': forms.NumberInput(attrs={'min': 40, 'max': 240, 'placeholder': '100'}), 'duration_seconds': forms.NumberInput(attrs={'min': 30, 'max': 1800, 'placeholder': '180'})}
        help_texts = {'duration_seconds': '30–1800 seconds (typical song: 180–240s). Required to start auto-scroll.'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.is_bound and not self.instance.pk and self.initial.get('duration_seconds') is None:
            self.initial['duration_seconds'] = 180

    def clean_content(self):
        content = self.cleaned_data['content']
        if not content.strip():
            raise forms.ValidationError('Add some chords, lyrics or tablature before saving.')
        converted = convert_chord_over_lyrics(content)
        if len(converted) > 50000:
            raise forms.ValidationError('The song sheet must be 50,000 characters or fewer after converting chords.')
        return converted

    def clean(self):
        cleaned = super().clean()
        title = cleaned.get('title')
        artist = cleaned.get('artist')
        if title and self.instance.owner_id:
            duplicate = Song.objects.filter(owner_id=self.instance.owner_id, title__iexact=title, artist__iexact=artist or '').exclude(pk=self.instance.pk)
            if duplicate.exists():
                self.add_error('title', 'You already have a song with this title and artist.')
        return cleaned


class PresetSongForm(forms.ModelForm):
    content = forms.CharField(
        label='Preset song sheet', max_length=50000, strip=False,
        widget=forms.Textarea(attrs={
            'rows': 18, 'spellcheck': 'false', 'wrap': 'off', 'class': 'song-editor',
        }),
        help_text='Paste lyrics, inline [C] chords, chord lines above lyrics, or six-line guitar tabs. Up to 50,000 characters.',
    )

    class Meta:
        model = PresetSong
        fields = (
            'title', 'artist', 'year', 'original_key', 'tempo_bpm', 'duration_seconds',
            'source_url', 'chord_source_url', 'is_published', 'content',
        )
        labels = {
            'artist': 'Artist', 'year': 'Release year (optional)',
            'tempo_bpm': 'Tempo (BPM)', 'duration_seconds': 'Duration (seconds)',
            'source_url': 'Song info URL (optional)',
            'chord_source_url': 'Chord reference URL (optional)',
            'is_published': 'Show in preset library',
        }
        widgets = {
            'year': forms.NumberInput(attrs={'min': 1, 'max': 9999}),
            'tempo_bpm': forms.NumberInput(attrs={'min': 40, 'max': 240, 'placeholder': '100'}),
            'duration_seconds': forms.NumberInput(attrs={'min': 30, 'max': 1800, 'placeholder': '180'}),
        }
        help_texts = {'duration_seconds': '30–1800 seconds (typical song: 180–240s). Required to start auto-scroll.'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.is_bound and not self.instance.pk and self.initial.get('duration_seconds') is None:
            self.initial['duration_seconds'] = 180

    def clean_content(self):
        content = self.cleaned_data['content']
        if not content.strip():
            raise forms.ValidationError('Add a song sheet before saving the preset.')
        converted = convert_chord_over_lyrics(content)
        if len(converted) > 50000:
            raise forms.ValidationError('The song sheet must be 50,000 characters or fewer after converting chords.')
        return converted

    def clean(self):
        cleaned = super().clean()
        title, artist = cleaned.get('title'), cleaned.get('artist')
        if title and artist and PresetSong.objects.filter(
            title__iexact=title, artist__iexact=artist,
        ).exclude(pk=self.instance.pk).exists():
            self.add_error('title', 'This artist already has a preset with that title.')
        return cleaned


class ChordDiagramForm(forms.ModelForm):
    strings = forms.CharField(help_text='Six values from low E to high e, separated by commas. Use x for muted, 0 for open, or frets 1–15. Example: x,3,2,0,1,0')
    fingers = forms.CharField(help_text='Six finger numbers from low E to high e. Use 0 for open or muted strings. Example: 0,3,2,0,1,0')

    class Meta:
        model = ChordDiagram
        fields = ('chord', 'name', 'strings', 'fingers', 'barre_fret', 'barre_from', 'barre_to')

    def clean_chord(self):
        chord = self.cleaned_data['chord'].strip()
        if not CHORD_NAME.fullmatch(chord):
            raise forms.ValidationError('Enter a supported chord name, such as Am or G/B.')
        return chord

    def clean_strings(self):
        values = [part.strip().lower() for part in self.cleaned_data['strings'].split(',')]
        if len(values) != 6 or any(v != 'x' and (not v.isdigit() or not 0 <= int(v) <= 15) for v in values):
            raise forms.ValidationError('Enter exactly six strings: x, 0, or fret 1–15.')
        return [-1 if v == 'x' else int(v) for v in values]

    def clean_fingers(self):
        values = [part.strip() for part in self.cleaned_data['fingers'].split(',')]
        if len(values) != 6 or any(not v.isdigit() or not 0 <= int(v) <= 4 for v in values):
            raise forms.ValidationError('Enter exactly six finger numbers from 0 to 4.')
        return [int(v) for v in values]

    def clean(self):
        cleaned = super().clean()
        strings, fingers = cleaned.get('strings'), cleaned.get('fingers')
        if strings and fingers:
            for index, (fret, finger) in enumerate(zip(strings, fingers), 1):
                if fret > 0 and finger == 0:
                    self.add_error('fingers', f'String {index} needs a finger number from 1 to 4.')
                if fret <= 0 and finger != 0:
                    self.add_error('fingers', f'String {index} cannot have a finger number.')
        barre = [cleaned.get(key) for key in ('barre_fret', 'barre_from', 'barre_to')]
        if any(value is not None for value in barre):
            if any(value is None for value in barre) or not (1 <= barre[0] <= 15 and 1 <= barre[1] <= 6 and barre[1] + 1 <= barre[2] <= 6):
                raise forms.ValidationError('A barre needs fret 1–15 and a range spanning at least two strings (1=low E, 6=high e).')
        return cleaned
