from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower
from django.urls import reverse

from songs.models import Song


class Setlist(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='setlists')
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=500, blank=True)
    event_date = models.DateField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at', '-pk']
        constraints = [models.UniqueConstraint(Lower('name'), 'owner', name='setlists_owner_name_ci_unique')]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('setlists:detail', args=[self.pk])


class SetlistSong(models.Model):
    setlist = models.ForeignKey(Setlist, on_delete=models.CASCADE, related_name='entries')
    song = models.ForeignKey(Song, on_delete=models.CASCADE, related_name='setlist_entries')
    position = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    key_override = models.CharField(max_length=2, choices=Song.KEYS, blank=True)
    capo_override = models.PositiveSmallIntegerField(blank=True, null=True, validators=[MaxValueValidator(12)])
    bpm_override = models.PositiveSmallIntegerField(blank=True, null=True, validators=[MinValueValidator(40), MaxValueValidator(240)])

    class Meta:
        ordering = ['position']
        constraints = [
            models.UniqueConstraint(fields=['setlist', 'song'], name='setlists_unique_song'),
            models.UniqueConstraint(fields=['setlist', 'position'], name='setlists_unique_position'),
            models.CheckConstraint(condition=models.Q(position__gte=1), name='setlists_position_positive'),
        ]


class StageSession(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'active', 'Active'
        ENDED = 'ended', 'Ended'

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='stage_sessions')
    setlist = models.ForeignKey(Setlist, on_delete=models.CASCADE, related_name='stage_sessions')
    login_session_key = models.CharField(max_length=40)
    current_position = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=6, choices=Status, default=Status.ACTIVE)
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['owner'], condition=models.Q(status='active'), name='setlists_one_active_stage_per_user')]

# Create your models here.
