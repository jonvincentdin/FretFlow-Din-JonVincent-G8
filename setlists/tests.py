from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from songs.models import Song
from .models import Setlist, SetlistSong, StageSession

User = get_user_model()


class SetlistTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.member = User.objects.create_user('player', 'player@example.com', 'Practice!75319')
        cls.other = User.objects.create_user('teacher', 'teacher@example.com', 'Practice!75319')
        cls.admin = User.objects.create_user('staff', 'staff@example.com', 'Practice!75319', is_staff=True)
        cls.song1 = Song.objects.create(owner=cls.member, title='First song', original_key='C', content='[C]First [G]line', duration_seconds=120, tempo_bpm=100)
        cls.song2 = Song.objects.create(owner=cls.member, title='Second song', original_key='D', content='[D]Second line', duration_seconds=180)
        cls.song3 = Song.objects.create(owner=cls.member, title='Third song', original_key='E', content='[E]Third line')
        cls.private = Song.objects.create(owner=cls.other, title='Private song', content='[A]Private')
        cls.setlist = Setlist.objects.create(owner=cls.member, name='Friday practice')
        cls.other_setlist = Setlist.objects.create(owner=cls.other, name='Private show')

    def setUp(self):
        self.client.force_login(self.member)

    def add(self, song):
        return self.client.post(reverse('setlists:add', args=[self.setlist.pk]), {'song': song.pk})

    def test_owner_scoped_pages_and_admin_boundary(self):
        private_url = self.other_setlist.get_absolute_url()
        self.assertEqual(self.client.get(private_url).status_code, 404)
        self.assertEqual(self.client.post(reverse('setlists:stage_start', args=[self.other_setlist.pk])).status_code, 404)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse('setlists:list')).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse('setlists:list')).status_code, 302)

    def test_create_edit_and_duplicate_name(self):
        response = self.client.post(reverse('setlists:create'), {'name': 'Morning set', 'description': 'Practice'})
        created = Setlist.objects.get(name='Morning set')
        self.assertRedirects(response, created.get_absolute_url())
        duplicate = self.client.post(reverse('setlists:create'), {'name': 'FRIDAY PRACTICE'})
        self.assertIn('name', duplicate.context['form'].errors)
        self.client.post(reverse('setlists:edit', args=[created.pk]), {'name': 'New morning set'})
        created.refresh_from_db()
        self.assertEqual(created.name, 'New morning set')

    def test_add_prevents_foreign_duplicate_and_fifty_first_song(self):
        self.assertEqual(self.add(self.private).status_code, 400)
        self.assertRedirects(self.add(self.song1), self.setlist.get_absolute_url())
        self.assertEqual(self.add(self.song1).status_code, 400)
        self.assertEqual(self.setlist.entries.count(), 1)
        Song.objects.bulk_create([Song(owner=self.member, title=f'Extra {i}', content='[C]Line') for i in range(49)])
        for song in Song.objects.filter(owner=self.member, title__startswith='Extra').order_by('pk')[:49]:
            self.add(song)
        self.assertEqual(self.setlist.entries.count(), 50)
        self.assertEqual(self.add(self.song2).status_code, 400)

    def test_title_only_draft_cannot_be_added_to_setlist(self):
        draft = Song.objects.create(owner=self.member, title='Creep', artist='Radiohead', content='')
        response = self.client.get(self.setlist.get_absolute_url())
        self.assertNotIn(draft, response.context['add_form'].fields['song'].queryset)
        self.assertEqual(self.add(draft).status_code, 400)
        self.assertFalse(self.setlist.entries.exists())

    def test_reorder_remove_and_song_cascade_close_gaps(self):
        for song in (self.song1, self.song2, self.song3):
            self.add(song)
        second = self.setlist.entries.get(song=self.song2)
        self.client.post(reverse('setlists:entry_move', args=[self.setlist.pk, second.pk]), {'direction': 'up'})
        self.assertEqual(list(self.setlist.entries.values_list('song_id', 'position')), [(self.song2.pk, 1), (self.song1.pk, 2), (self.song3.pk, 3)])
        self.client.post(reverse('setlists:entry_remove', args=[self.setlist.pk, second.pk]))
        self.assertEqual(list(self.setlist.entries.values_list('position', flat=True)), [1, 2])
        self.song1.delete()
        self.assertEqual(list(self.setlist.entries.values_list('position', flat=True)), [1])

    def test_overrides_apply_only_inside_stage_view(self):
        self.add(self.song1)
        entry = self.setlist.entries.get()
        response = self.client.post(reverse('setlists:entry_edit', args=[self.setlist.pk, entry.pk]), {'key_override': 'D', 'capo_override': 2, 'bpm_override': 140})
        self.assertRedirects(response, self.setlist.get_absolute_url())
        self.client.post(reverse('setlists:stage_start', args=[self.setlist.pk]))
        stage = self.client.get(reverse('setlists:stage', args=[self.setlist.pk]))
        self.assertContains(stage, 'Key D')
        self.assertContains(stage, 'Capo 2')
        self.assertContains(stage, '140 BPM')
        self.assertContains(stage, 'data-chord="C"')
        self.assertContains(stage, 'chord-diagram-data')
        self.song1.refresh_from_db()
        self.assertEqual(self.song1.original_key, 'C')
        self.assertEqual(self.song1.tempo_bpm, 100)

    def test_stage_requires_nonempty_setlist_and_navigation_stays_bounded(self):
        self.assertRedirects(self.client.post(reverse('setlists:stage_start', args=[self.setlist.pk])), self.setlist.get_absolute_url())
        self.add(self.song1)
        self.add(self.song2)
        self.assertRedirects(self.client.post(reverse('setlists:stage_start', args=[self.setlist.pk])), reverse('setlists:stage', args=[self.setlist.pk]))
        self.assertContains(self.client.get(reverse('setlists:stage', args=[self.setlist.pk])), 'First song')
        nav = reverse('setlists:stage_navigate', args=[self.setlist.pk])
        self.client.post(nav, {'direction': 'next'})
        self.client.post(nav, {'direction': 'next'})
        self.assertContains(self.client.get(reverse('setlists:stage', args=[self.setlist.pk])), 'Second song')
        self.client.post(nav, {'direction': 'previous'})
        self.assertContains(self.client.get(reverse('setlists:stage', args=[self.setlist.pk])), 'First song')
        self.assertEqual(StageSession.objects.filter(owner=self.member, status='active').count(), 1)

    def test_stage_auto_scroll_requires_song_duration(self):
        self.add(self.song3)
        self.client.post(reverse('setlists:stage_start', args=[self.setlist.pk]))
        stage = self.client.get(reverse('setlists:stage', args=[self.setlist.pk]))
        self.assertContains(stage, '<button class="scroll-toggle" type="button" disabled>Start auto-scroll</button>', html=True)
        self.assertContains(stage, 'class="scroll-speed" type="range" min="40" max="240"')
        self.assertContains(stage, 'Add a duration (30–1800 seconds) to this song to use auto-scroll.')
        self.song3.duration_seconds = 150
        self.song3.save(update_fields=['duration_seconds'])
        stage_with_duration = self.client.get(reverse('setlists:stage', args=[self.setlist.pk]))
        self.assertContains(stage_with_duration, '<button class="scroll-toggle" type="button">Start auto-scroll</button>', html=True)
        self.assertContains(stage_with_duration, 'data-duration="150"')

    def test_stage_auto_advance_sets_has_next_and_preserves_autoplay(self):
        self.add(self.song1)
        self.add(self.song2)
        self.client.post(reverse('setlists:stage_start', args=[self.setlist.pk]))
        stage_url = reverse('setlists:stage', args=[self.setlist.pk])
        first = self.client.get(stage_url)
        self.assertContains(first, 'data-has-next="true"')
        self.assertContains(first, 'data-autoplay="false"')
        self.assertContains(first, 'class="stage-next-form"')
        nav = reverse('setlists:stage_navigate', args=[self.setlist.pk])
        response = self.client.post(nav, {'direction': 'next', 'autoplay': '1'})
        self.assertRedirects(response, f'{stage_url}?autoplay=1')
        second = self.client.get(f'{stage_url}?autoplay=1')
        self.assertContains(second, 'Second song')
        self.assertContains(second, 'data-has-next="false"')
        self.assertContains(second, 'data-autoplay="true"')

    def test_stage_preloads_every_song_and_syncs_position_without_reload(self):
        self.add(self.song1)
        self.add(self.song2)
        self.client.post(reverse('setlists:stage_start', args=[self.setlist.pk]))
        stage = self.client.get(reverse('setlists:stage', args=[self.setlist.pk]))
        self.assertContains(stage, 'class="stage-song"', count=2)
        self.assertContains(stage, 'data-title="Second song"')
        nav = reverse('setlists:stage_navigate', args=[self.setlist.pk])
        response = self.client.post(nav, {'direction': 'next', 'position': '2'}, HTTP_X_REQUESTED_WITH='fetch')
        self.assertEqual(response.status_code, 204)
        self.assertEqual(StageSession.objects.get(owner=self.member, status='active').current_position, 2)
        self.client.post(nav, {'position': '99'}, HTTP_X_REQUESTED_WITH='fetch')
        self.assertEqual(StageSession.objects.get(owner=self.member, status='active').current_position, 2)

    def test_stage_session_ends_on_exit_or_logout(self):
        self.add(self.song1)
        self.client.post(reverse('setlists:stage_start', args=[self.setlist.pk]))
        stage_url = reverse('setlists:stage', args=[self.setlist.pk])
        self.client.post(reverse('setlists:stage_end', args=[self.setlist.pk]))
        self.assertRedirects(self.client.get(stage_url), self.setlist.get_absolute_url())
        self.client.post(reverse('setlists:stage_start', args=[self.setlist.pk]))
        self.client.post(reverse('accounts:logout'))
        self.assertFalse(StageSession.objects.filter(owner=self.member, status='active').exists())
        self.assertEqual(self.client.get(stage_url).status_code, 302)

    def test_csrf_protects_setlist_mutations(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.member)
        self.assertEqual(client.post(reverse('setlists:create'), {'name': 'No CSRF'}).status_code, 403)
