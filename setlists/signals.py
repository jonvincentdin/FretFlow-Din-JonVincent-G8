from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import SetlistSong


@receiver(post_delete, sender=SetlistSong)
def close_position_gap(sender, instance, **kwargs):
    """Keep positions consecutive after a remove or a song cascade deletion."""
    for position, entry in enumerate(SetlistSong.objects.filter(setlist_id=instance.setlist_id).order_by('position'), 1):
        if entry.position != position:
            SetlistSong.objects.filter(pk=entry.pk).update(position=position)
