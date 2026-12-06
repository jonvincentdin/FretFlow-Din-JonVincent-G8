import os
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from setlists.models import Setlist, SetlistSong
from songs.models import Song


class DemoSeedTests(TestCase):
    def test_requires_passwords_without_creating_accounts(self):
        with patch.dict(os.environ, {'FRETFLOW_DEMO_MEMBER_PASSWORD': '', 'FRETFLOW_DEMO_ADMIN_PASSWORD': ''}):
            with self.assertRaises(CommandError):
                call_command('seed_demo', stdout=StringIO())
        self.assertEqual(get_user_model().objects.count(), 0)

    def test_seed_is_idempotent_and_keeps_demo_roles_separate(self):
        out = StringIO()
        with patch.dict(os.environ, {'FRETFLOW_DEMO_MEMBER_PASSWORD': 'DemoMember2026!', 'FRETFLOW_DEMO_ADMIN_PASSWORD': 'DemoAdmin2026!'}):
            call_command('seed_demo', stdout=out)
            call_command('seed_demo', stdout=out)
        user_model = get_user_model()
        member = user_model.objects.get(username='demo_member_g8')
        admin = user_model.objects.get(username='demo_admin_g8')
        self.assertTrue(member.check_password('DemoMember2026!'))
        self.assertFalse(member.is_staff)
        self.assertTrue(admin.is_staff)
        self.assertFalse(admin.is_superuser)
        self.assertEqual(Song.objects.filter(owner=member).count(), 3)
        self.assertEqual(Song.objects.filter(owner=admin).count(), 0)
        self.assertEqual(Setlist.objects.filter(owner=member).count(), 1)
        self.assertEqual(SetlistSong.objects.filter(setlist__owner=member).count(), 3)
        self.assertNotIn('DemoMember2026!', out.getvalue())
