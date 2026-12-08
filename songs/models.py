from django.conf import settings
from django.core.validators import MaxLengthValidator
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils.text import slugify


class Song(models.Model):
    KEYS = [(note, note) for note in ('C', 'C#', 'Db', 'D', 'D#', 'Eb', 'E', 'F', 'F#', 'Gb', 'G', 'G#', 'Ab', 'A', 'A#', 'Bb', 'B')]
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='songs',
    )
    title = models.CharField(max_length=150)
    artist = models.CharField(max_length=150, blank=True)
    original_key = models.CharField(max_length=2, choices=KEYS, default='C')
    tempo_bpm = models.PositiveSmallIntegerField(blank=True, null=True, validators=[MinValueValidator(40), MaxValueValidator(240)])
    duration_seconds = models.PositiveSmallIntegerField(blank=True, null=True, validators=[MinValueValidator(30), MaxValueValidator(1800)])
    content = models.TextField(validators=[MaxLengthValidator(50000)])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at', '-pk']
        indexes = [models.Index(fields=['owner', '-updated_at'], name='songs_owner_updated_idx')]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('songs:detail', kwargs={'pk': self.pk})


class PresetSong(models.Model):
    """A staff-maintained sheet that members can copy into their own library."""

    slug = models.SlugField(max_length=180, unique=True)
    title = models.CharField(max_length=150)
    artist = models.CharField(max_length=150)
    year = models.PositiveSmallIntegerField(blank=True, null=True)
    original_key = models.CharField(max_length=2, choices=Song.KEYS, default='C')
    tempo_bpm = models.PositiveSmallIntegerField(blank=True, null=True, validators=[MinValueValidator(40), MaxValueValidator(240)])
    duration_seconds = models.PositiveSmallIntegerField(blank=True, null=True, validators=[MinValueValidator(30), MaxValueValidator(1800)])
    content = models.TextField(validators=[MaxLengthValidator(50000)])
    source_url = models.URLField(max_length=500, blank=True)
    chord_source_url = models.URLField(max_length=500, blank=True)
    is_published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['artist', 'title', 'pk']

    def __str__(self):
        return f'{self.title} — {self.artist}'

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(f'{self.artist}-{self.title}')[:160] or 'preset-song'
            slug = base
            suffix = 2
            while PresetSong.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base[:160 - len(str(suffix)) - 1]}-{suffix}'
                suffix += 1
            self.slug = slug
        return super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('songs:admin_preset_edit', kwargs={'pk': self.pk})


class ChordDiagram(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='chord_diagrams')
    chord = models.CharField(max_length=20)
    name = models.CharField(max_length=50)
    strings = models.JSONField()
    fingers = models.JSONField()
    barre_fret = models.PositiveSmallIntegerField(blank=True, null=True)
    barre_from = models.PositiveSmallIntegerField(blank=True, null=True)
    barre_to = models.PositiveSmallIntegerField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['owner', 'chord', 'name'], name='songs_diagram_owner_chord_name_unique')]

    def __str__(self):
        return f'{self.chord} - {self.name}'
