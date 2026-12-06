"""Create disposable evaluation accounts and a small owned music library.

Passwords must be supplied as environment variables when this command runs.
It does not overwrite edited demo songs or setlists on subsequent runs.
"""

import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from songs.models import Song
from setlists.models import Setlist, SetlistSong


class Command(BaseCommand):
    help = 'Create Member and read-only Admin demonstration accounts with sample songs and a setlist.'

    @transaction.atomic
    def handle(self, *args, **options):
        passwords = {
            'demo_member_g8': os.environ.get('FRETFLOW_DEMO_MEMBER_PASSWORD'),
            'demo_admin_g8': os.environ.get('FRETFLOW_DEMO_ADMIN_PASSWORD'),
        }
        if not all(passwords.values()):
            raise CommandError('Set FRETFLOW_DEMO_MEMBER_PASSWORD and FRETFLOW_DEMO_ADMIN_PASSWORD before running seed_demo.')
        user_model = get_user_model()
        for password in passwords.values():
            try:
                validate_password(password)
            except ValidationError as exc:
                raise CommandError(f'A demo password does not meet account rules: {exc}') from exc

        accounts = {}
        for username, email, staff in (
            ('demo_member_g8', 'demo-member-g8@example.com', False),
            ('demo_admin_g8', 'demo-admin-g8@example.com', True),
        ):
            user = user_model.objects.filter(username=username).first()
            if user and user.email != email:
                raise CommandError(f'{username} already exists with another email; choose a fresh database or resolve it privately.')
            if user is None:
                user = user_model(username=username, email=email)
            user.is_staff = staff
            user.is_superuser = False
            user.is_active = True
            user.set_password(passwords[username])
            user.save()
            accounts[username] = user

        member = accounts['demo_member_g8']
        examples = [
            ('Morning Light', 'FretFlow Demo', 'C', 96, 150, '[C]Morning light [G]finds its way\n[Am]Slow down and [F]play.\n'),
            ('Evening Practice', 'FretFlow Demo', 'D', 120, 180, '[D]Play another [A]line\n[Bm]Keep the rhythm [G]steady.\n'),
            ('Six-String Warmup', 'FretFlow Demo', 'E', 80, 120, 'e|--0--2--3--|\nB|--0--3--0--|\nG|--1--2--0--|\nD|--2--0--0--|\nA|--2--0--2--|\nE|--0--0--3--|\n'),
        ]
        songs = []
        for title, artist, key, bpm, duration, content in examples:
            song, _ = Song.objects.get_or_create(owner=member, title=title, artist=artist, defaults={
                'original_key': key, 'tempo_bpm': bpm, 'duration_seconds': duration, 'content': content,
            })
            songs.append(song)
        setlist, _ = Setlist.objects.get_or_create(owner=member, name='Demo Practice Set', defaults={'description': 'Sample setlist for evaluating Stage View'})
        for song in songs:
            if not SetlistSong.objects.filter(setlist=setlist, song=song).exists():
                SetlistSong.objects.create(setlist=setlist, song=song, position=setlist.entries.count() + 1)
        self.stdout.write(self.style.SUCCESS('Demo accounts and sample music are ready: demo_member_g8, demo_admin_g8.'))
