from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import Client, RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.views.defaults import server_error

from .models import Song
from .chart import format_chart
from .music import capo_suggestions, shift_chord, transpose_chart
from .models import ChordDiagram

User = get_user_model()


class ChartFormatterTests(SimpleTestCase):
    def test_bracketed_chords_stay_with_the_following_lyric(self):
        blocks = format_chart('Before [Am]take your time [G/B]tonight')
        self.assertEqual(blocks, [{
            'kind': 'chords', 'parts': [
                {'chord': '', 'lyric': 'Before '},
                {'chord': 'Am', 'lyric': 'take your time '},
                {'chord': 'G/B', 'lyric': 'tonight'},
            ],
        }])

    def test_tab_strings_scroll_as_one_aligned_block(self):
        blocks = format_chart('e|--0--3--|\nB|--1--0--|\nG|--0--0--|\nD|--2--0--|\nA|--3--2--|\nE|--0--3--|\nVerse')
        self.assertEqual(blocks[0], {
            'kind': 'tab', 'text': 'e|--0--3--|\nB|--1--0--|\nG|--0--0--|\nD|--2--0--|\nA|--3--2--|\nE|--0--3--|',
        })
        self.assertEqual(blocks[1], {'kind': 'text', 'text': 'Verse'})

    def test_unknown_brackets_and_blank_lines_remain_visible(self):
        blocks = format_chart('[Verse 1]\n\n[H]Unknown [C]known')
        self.assertEqual(blocks[0], {'kind': 'text', 'text': '[Verse 1]', 'warning': True})
        self.assertEqual(blocks[1], {'kind': 'blank'})
        self.assertEqual(blocks[2]['parts'][0], {'chord': '', 'lyric': '[H]Unknown '})

    def test_malformed_tab_is_warned_and_kept_as_plain_text(self):
        block = format_chart('e|--0--|\nB|--1--|')[0]
        self.assertEqual(block['kind'], 'text')
        self.assertTrue(block['warning'])

    def test_transposition_shifts_root_and_slash_bass_without_touching_source(self):
        source = '[C]hello [G/B]world [H]unknown'
        blocks = transpose_chart(source, 2, 0, 'sharps')
        self.assertEqual([p['chord'] for p in blocks[0]['parts'] if p['chord']], ['D', 'A/C#'])
        self.assertIn('[H]unknown', blocks[0]['parts'][-1]['lyric'])
        self.assertEqual(source, '[C]hello [G/B]world [H]unknown')
        self.assertEqual(shift_chord('G/B', -2, 'flats'), 'F/A')

    def test_capo_assistant_limits_and_ranks_recommendations(self):
        results = capo_suggestions('[C] [G] [Am]')
        self.assertEqual(len(results), 3)
        self.assertEqual(results[0]['fret'], 0)
        self.assertGreaterEqual(results[0]['score'], results[1]['score'])


@override_settings(DEBUG=False)
class ErrorPageTests(SimpleTestCase):
    def test_unknown_url_uses_custom_404_page(self):
        response = self.client.get('/missing-page/')
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, 'Page not found', status_code=404)
        self.assertNotIn('Traceback', response.content.decode())

    def test_server_error_uses_custom_500_page_without_traceback(self):
        response = server_error(RequestFactory().get('/'))
        self.assertEqual(response.status_code, 500)
        self.assertContains(response, 'Something went wrong', status_code=500)
        self.assertNotIn('Traceback', response.content.decode())


class SongTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.member = User.objects.create_user('player', 'player@example.com', 'Practice!75319')
        cls.other = User.objects.create_user('teacher', 'teacher@example.com', 'Practice!75319')
        cls.admin = User.objects.create_user('owner', 'admin@example.com', 'Practice!75319', is_staff=True)
        cls.song = Song.objects.create(owner=cls.member, title='Morning practice', artist='Original exercise', content='[C] Play a little [G] longer.\n')
        cls.private = Song.objects.create(owner=cls.other, title='Private lesson', artist='Another teacher', content='Private notes')

    def setUp(self):
        self.client.force_login(self.member)

    def data(self, **changes):
        return {'title': 'Evening exercise', 'artist': 'Practice room', 'original_key': 'A', 'content': '[Am] Take your time.\n', **changes}

    def test_anonymous_users_must_sign_in(self):
        self.client.logout()
        urls = [reverse('songs:list'), reverse('songs:create')]
        urls += [reverse(f'songs:{action}', args=[self.song.pk]) for action in ('detail', 'edit', 'delete')]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response.url.startswith(reverse('accounts:login')))

    def test_admin_cannot_open_members_music_workspace(self):
        self.client.force_login(self.admin)
        urls = [reverse('songs:list'), reverse('songs:create')]
        urls += [reverse(f'songs:{action}', args=[self.song.pk]) for action in ('detail', 'edit', 'delete')]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(reverse('songs:create'), self.data()).status_code, 403)

    def test_creation_uses_signed_in_owner_even_when_another_owner_is_posted(self):
        response = self.client.post(reverse('songs:create'), self.data(owner=self.other.pk))
        song = Song.objects.get(title='Evening exercise')
        self.assertEqual(song.owner, self.member)
        self.assertRedirects(response, song.get_absolute_url())

    def test_creation_requires_title_and_nonblank_sheet(self):
        for data in ({}, self.data(title='   '), self.data(content=' \t\n  ')):
            with self.subTest(data=data):
                response = self.client.post(reverse('songs:create'), data)
                self.assertTrue(response.context['form'].errors)
        self.assertEqual(Song.objects.count(), 2)

    def test_original_sheet_spacing_is_preserved(self):
        sheet = '  [C]   [G]\n\te|---0---3---|\n\n'
        self.client.post(reverse('songs:create'), self.data(content=sheet))
        self.assertEqual(Song.objects.get(title='Evening exercise').content, sheet)

    def test_saved_song_renders_formatted_chart_and_original_source(self):
        response = self.client.get(self.song.get_absolute_url())
        self.assertContains(response, 'Formatted song chart')
        self.assertContains(response, 'data-chord="C"')
        self.assertContains(response, 'data-chord="G"')
        self.assertContains(response, 'View original text')
        self.assertContains(response, '[C] Play a little [G] longer.')

    def test_sheet_and_metadata_length_limits(self):
        response = self.client.post(reverse('songs:create'), self.data(title='t' * 201, artist='a' * 151, content='x' * 50001))
        for field in ('title', 'artist', 'content'):
            self.assertIn(field, response.context['form'].errors)

    def test_sheet_validation_error_is_linked_to_textarea(self):
        response = self.client.post(reverse('songs:create'), self.data(content='   '))
        textarea = response.content.decode().split('<textarea', 1)[1].split('>', 1)[0]
        self.assertIn('id_content_error', textarea)
        self.assertIn('id_content_helptext', textarea)
        self.assertContains(response, 'Add some chords, lyrics or tablature before saving.')

    def test_artist_is_optional_and_duplicate_titles_are_allowed(self):
        self.client.post(reverse('songs:create'), self.data(title=self.song.title, artist=''))
        self.assertEqual(Song.objects.filter(owner=self.member, title=self.song.title).count(), 2)

    def test_library_only_lists_own_songs(self):
        response = self.client.get(reverse('songs:list'))
        self.assertContains(response, self.song.title)
        self.assertNotContains(response, self.private.title)
        self.assertEqual(response.context['page_obj'].paginator.count, 1)

    def test_search_matches_title_or_artist_within_own_library(self):
        for query in ('MORNING', 'original'):
            with self.subTest(query=query):
                response = self.client.get(reverse('songs:list'), {'q': query})
                self.assertContains(response, self.song.title)
        response = self.client.get(reverse('songs:list'), {'q': 'Private lesson'})
        self.assertContains(response, 'No matching songs.')
        self.assertNotContains(response, 'href="' + self.private.get_absolute_url() + '"')
        self.assertEqual(response.context['page_obj'].paginator.count, 0)

    def test_library_pagination_is_scoped_and_search_survives_page_links(self):
        Song.objects.bulk_create([
            Song(owner=self.member, title=f'Paged exercise {i:02}', content='[C] Practice')
            for i in range(24)
        ])
        response = self.client.get(reverse('songs:list'), {'q': 'Paged'})
        self.assertEqual(len(response.context['page_obj']), 20)
        self.assertContains(response, '?q=Paged&amp;page=2')
        second = self.client.get(reverse('songs:list'), {'q': 'Paged', 'page': 2})
        self.assertEqual(len(second.context['page_obj']), 4)
        self.assertEqual(second.context['page_obj'].paginator.count, 24)

    def test_other_members_song_returns_404_for_reads_and_writes(self):
        for action in ('detail', 'edit', 'delete'):
            url = reverse(f'songs:{action}', args=[self.private.pk])
            with self.subTest(action=action):
                self.assertEqual(self.client.get(url).status_code, 404)
                if action != 'detail':
                    self.assertEqual(self.client.post(url, self.data()).status_code, 404)
        self.private.refresh_from_db()
        self.assertEqual(self.private.title, 'Private lesson')

    def test_missing_song_id_returns_404_for_reads_and_writes(self):
        for action in ('detail', 'edit', 'delete'):
            url = reverse(f'songs:{action}', args=[999999])
            with self.subTest(action=action):
                self.assertEqual(self.client.get(url).status_code, 404)
                if action != 'detail':
                    self.assertEqual(self.client.post(url, self.data()).status_code, 404)

    def test_edit_updates_song_but_keeps_owner_and_creation_time(self):
        created = self.song.created_at
        response = self.client.post(reverse('songs:edit', args=[self.song.pk]), self.data(owner=self.other.pk))
        self.assertRedirects(response, self.song.get_absolute_url())
        self.song.refresh_from_db()
        self.assertEqual(self.song.title, 'Evening exercise')
        self.assertEqual(self.song.owner, self.member)
        self.assertEqual(self.song.created_at, created)

    def test_invalid_edit_preserves_saved_content(self):
        before = self.song.content
        response = self.client.post(reverse('songs:edit', args=[self.song.pk]), self.data(content=''))
        self.assertIn('content', response.context['form'].errors)
        self.song.refresh_from_db()
        self.assertEqual(self.song.content, before)

    def test_delete_requires_explicit_post_confirmation(self):
        url = reverse('songs:delete', args=[self.song.pk])
        self.assertContains(self.client.get(url), 'Keep song')
        self.assertTrue(Song.objects.filter(pk=self.song.pk).exists())
        response = self.client.post(url)
        self.assertRedirects(response, reverse('songs:list'))
        self.assertFalse(Song.objects.filter(pk=self.song.pk).exists())
        self.assertTrue(Song.objects.filter(pk=self.private.pk).exists())

    def test_csrf_is_required_for_song_writes(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.member)
        urls = [reverse('songs:create')]
        urls += [reverse(f'songs:{action}', args=[self.song.pk]) for action in ('edit', 'delete')]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(client.post(url, self.data()).status_code, 403)

    def test_song_sheet_and_metadata_are_escaped(self):
        self.song.title = '<script>alert(1)</script>'
        self.song.content = '<img src=x onerror=alert(1)>\n[C] Keep the text.'
        self.song.save()
        response = self.client.get(self.song.get_absolute_url())
        self.assertNotContains(response, '<script>alert(1)</script>')
        self.assertContains(response, '&lt;script&gt;alert(1)&lt;/script&gt;')
        self.assertContains(response, '&lt;img src=x onerror=alert(1)&gt;')

    def test_dashboard_counts_only_own_songs_and_caps_recent_list(self):
        Song.objects.bulk_create([
            Song(owner=self.member, title=f'Saved {i}', content='[G] Go slowly')
            for i in range(6)
        ])
        response = self.client.get(reverse('accounts:member_dashboard'))
        self.assertEqual(response.context['song_count'], 7)
        self.assertEqual(len(response.context['recent_songs']), 5)
        self.assertNotContains(response, self.private.title)

    def test_edit_moves_song_to_top_of_recent_library(self):
        newer = Song.objects.create(owner=self.member, title='Another exercise', content='[D] Rest')
        Song.objects.filter(pk=self.song.pk).update(updated_at=timezone.now() - timedelta(days=1))
        self.assertEqual(self.client.get(reverse('songs:list')).context['page_obj'][0].pk, newer.pk)
        self.client.post(reverse('songs:edit', args=[self.song.pk]), self.data())
        self.assertEqual(self.client.get(reverse('songs:list')).context['page_obj'][0].pk, self.song.pk)

    def test_duplicate_title_artist_for_same_member_is_rejected(self):
        response = self.client.post(reverse('songs:create'), self.data(title='MORNING PRACTICE', artist='Original exercise'))
        self.assertIn('title', response.context['form'].errors)
        self.assertEqual(Song.objects.filter(owner=self.member).count(), 1)

    def test_chart_controls_validate_bounds_and_use_profile_accidentals(self):
        self.member.preferred_accidentals = 'flats'
        self.member.save()
        response = self.client.get(self.song.get_absolute_url(), {'shift': 1, 'capo': 0})
        self.assertContains(response, 'data-chord="Db"')
        self.assertContains(response, 'Sounding key Db')
        response = self.client.get(self.song.get_absolute_url(), {'shift': 999, 'capo': -5})
        self.assertEqual(response.context['offset'], 0)
        self.assertEqual(response.context['capo'], 0)

    def test_custom_diagram_is_owner_scoped_and_validated(self):
        url = reverse('songs:diagrams')
        data = {'chord': 'C', 'name': 'My voicing', 'strings': 'x,3,2,0,1,0', 'fingers': '0,3,2,0,1,0'}
        response = self.client.post(url, data)
        self.assertRedirects(response, url)
        diagram = ChordDiagram.objects.get(owner=self.member)
        self.assertEqual(diagram.strings, [-1, 3, 2, 0, 1, 0])
        self.assertContains(self.client.get(self.song.get_absolute_url()), 'My voicing')
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(self.private.get_absolute_url()), 'My voicing')
        self.assertEqual(self.client.post(reverse('songs:diagram_delete', args=[diagram.pk])).status_code, 404)

    def test_auto_scroll_requires_valid_duration(self):
        response = self.client.post(reverse('songs:edit', args=[self.song.pk]), self.data(duration_seconds=120, tempo_bpm=100))
        self.assertEqual(response.status_code, 302)
        page = self.client.get(self.song.get_absolute_url())
        self.assertContains(page, 'data-duration="120"')
        self.assertContains(page, 'data-bpm="100"')
        invalid = self.client.post(reverse('songs:edit', args=[self.song.pk]), self.data(duration_seconds=29, tempo_bpm=241))
        self.assertIn('duration_seconds', invalid.context['form'].errors)
        self.assertIn('tempo_bpm', invalid.context['form'].errors)
