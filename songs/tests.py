from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import Client, RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.views.defaults import server_error

from .models import PresetSong, Song
from .catalog import CATALOG_BY_SLUG
from .chart import CHORD_MARKER, CHORD_NAME, format_chart
from .chord_import import convert_chord_over_lyrics
from .music import capo_suggestions, shift_chord, transpose_chart
from .models import ChordDiagram

User = get_user_model()


class ChordImportTests(SimpleTestCase):
    def test_chord_lines_are_aligned_with_lyrics_and_sections(self):
        raw = '[Verse 1]\nC       G\nMorning road\n\n[Instrumental]\nC   G\nC   G'
        converted = convert_chord_over_lyrics(raw)
        self.assertEqual(converted, 'Verse 1\n[C]Morning [G]road\n\nInstrumental\n[C]   [G]\n[C]   [G]')

    def test_gap_and_lyric_indentation_between_chords_are_saved(self):
        raw = '[Verse 1]\nC       C/E\n        Morning road'
        self.assertEqual(convert_chord_over_lyrics(raw), 'Verse 1\n[C]        [C/E]Morning road')

    def test_copied_space_entities_and_line_continuations_are_cleaned(self):
        raw = '&#x20;\\\n[Verse 1]\\\nC       G\\\n&#x20;Morning road\\'
        self.assertEqual(convert_chord_over_lyrics(raw), 'Verse 1\n[C] Morning[G] road')

    def test_existing_inline_sheet_and_tab_are_left_alone(self):
        for raw in ('Morning [C]light\n[Am]Open road', 'e|--0--|\nB|--1--|\nG|--0--|\nD|--2--|\nA|--3--|\nE|-----|'):
            with self.subTest(raw=raw):
                self.assertEqual(convert_chord_over_lyrics(raw), raw)


class ChartFormatterTests(SimpleTestCase):
    def test_every_catalog_arrangement_uses_renderable_chords(self):
        self.assertEqual(len(CATALOG_BY_SLUG), 12)
        for song in CATALOG_BY_SLUG.values():
            with self.subTest(song=song.slug):
                chords = CHORD_MARKER.findall(song.content)
                self.assertTrue(chords)
                self.assertTrue(all(CHORD_NAME.fullmatch(chord) for chord in chords))
                self.assertFalse(any(block.get('warning') for block in format_chart(song.content)))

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

    def test_two_song_sheet_input_methods_and_ascii_save(self):
        page = self.client.get(reverse('songs:create'))
        self.assertContains(page, 'Lyrics + chords')
        self.assertContains(page, 'ASCII sheet')
        self.assertContains(page, 'Paste a full set of lyrics')
        raw = 'Verse 1\nHello[C] world\n[Am]Another line'
        response = self.client.post(reverse('songs:create'), self.data(
            title='Inline example', content=raw, sheet_input_mode='ascii',
        ))
        saved = Song.objects.get(owner=self.member, title='Inline example')
        self.assertRedirects(response, saved.get_absolute_url())
        self.assertEqual(saved.content, raw)
        self.assertContains(self.client.get(saved.get_absolute_url()), 'data-chord="C"')

    def test_ascii_mode_survives_form_errors(self):
        response = self.client.post(reverse('songs:create'), self.data(
            title='Needs a sheet', content=' ', sheet_input_mode='ascii',
        ))
        self.assertEqual(response.context['input_mode'], 'ascii')
        self.assertContains(response, 'value="ascii"')
        self.assertIn('content', response.context['form'].errors)

    def test_chord_above_lyrics_sheet_converts_when_saved(self):
        raw = '[Verse 1]\nC       G\nMorning road\n\n[Chorus]\nAm      F\nOpen    way'
        response = self.client.post(reverse('songs:create'), self.data(
            title='Practice chart', content=raw, sheet_input_mode='ascii',
        ))
        song = Song.objects.get(owner=self.member, title='Practice chart')
        self.assertRedirects(response, song.get_absolute_url())
        self.assertEqual(song.content, 'Verse 1\n[C]Morning [G]road\n\nChorus\n[Am]Open    [F]way')
        reader = self.client.get(song.get_absolute_url())
        self.assertContains(reader, 'data-chord="C"')
        self.assertContains(reader, 'data-chord="F"')

    def test_artist_is_optional_and_duplicate_titles_are_allowed(self):
        self.client.post(reverse('songs:create'), self.data(title=self.song.title, artist=''))
        self.assertEqual(Song.objects.filter(owner=self.member, title=self.song.title).count(), 2)

    def test_library_only_lists_own_songs(self):
        response = self.client.get(reverse('songs:list'))
        self.assertContains(response, self.song.title)
        self.assertNotContains(response, self.private.title)
        self.assertEqual(response.context['page_obj'].paginator.count, 1)

    def test_catalog_song_adds_an_editable_private_chord_sheet(self):
        catalog = reverse('songs:catalog')
        add = reverse('songs:catalog_add', args=['radiohead-creep'])
        page = self.client.get(catalog)
        self.assertContains(page, 'Ed Sheeran')
        self.assertContains(page, 'Radiohead')
        self.assertContains(page, 'Shape of You')
        self.assertContains(page, 'Creep')
        self.assertContains(page, 'Admins maintain these presets.')
        self.assertContains(page, 'Chord reference')
        self.assertEqual(self.client.get(add).status_code, 405)
        response = self.client.post(add)
        song = Song.objects.get(owner=self.member, title='Creep', artist='Radiohead')
        self.assertEqual(song.original_key, 'G')
        self.assertIn('[G]', song.content)
        self.assertIn('[Cm]', song.content)
        self.assertRedirects(response, song.get_absolute_url())
        self.assertContains(self.client.get(song.get_absolute_url()), 'Start auto-scroll')
        library = self.client.get(reverse('songs:list'))
        self.assertContains(library, 'Creep')
        self.assertNotContains(library, 'Chart to add')
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(song.get_absolute_url()).status_code, 404)

    def test_catalog_add_is_idempotent_and_sheet_can_be_edited(self):
        add = reverse('songs:catalog_add', args=['ed-sheeran-perfect'])
        first = self.client.post(add)
        song = Song.objects.get(owner=self.member, title='Perfect', artist='Ed Sheeran')
        self.assertRedirects(first, song.get_absolute_url())
        self.assertRedirects(self.client.post(add), song.get_absolute_url())
        self.assertEqual(Song.objects.filter(owner=self.member, title='Perfect').count(), 1)
        response = self.client.post(reverse('songs:edit', args=[song.pk]), {
            'title': 'Perfect', 'artist': 'Ed Sheeran', 'original_key': 'G', 'content': '[G]Practice chart',
        })
        self.assertRedirects(response, song.get_absolute_url())
        song.refresh_from_db()
        self.assertEqual(song.original_key, 'G')
        self.assertEqual(song.content, '[G]Practice chart')
        self.assertRedirects(self.client.post(add), song.get_absolute_url())
        song.refresh_from_db()
        self.assertEqual(song.content, '[G]Practice chart')

    def test_existing_catalog_draft_can_receive_starter_chords(self):
        draft = Song.objects.create(owner=self.member, title='Photograph', artist='Ed Sheeran', content='')
        catalog = self.client.get(reverse('songs:catalog'))
        self.assertContains(catalog, 'Add preset sheet')
        self.assertContains(self.client.get(draft.get_absolute_url()), 'Add starter chords')
        self.assertRedirects(self.client.post(reverse('songs:catalog_add', args=['ed-sheeran-photograph'])), draft.get_absolute_url())
        draft.refresh_from_db()
        self.assertEqual(draft.original_key, 'E')
        self.assertIn('[C#m]', draft.content)

    def test_catalog_add_rejects_unknown_song_and_staff(self):
        self.assertEqual(self.client.post(reverse('songs:catalog_add', args=['unknown-song'])).status_code, 404)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse('songs:catalog')).status_code, 403)
        self.assertEqual(self.client.post(reverse('songs:catalog_add', args=['radiohead-creep'])).status_code, 403)

    def test_staff_can_edit_preset_sheet_for_future_imports(self):
        self.assertEqual(PresetSong.objects.count(), 12)
        preset = PresetSong.objects.get(slug='radiohead-creep')
        old_sheet = preset.content
        self.client.post(reverse('songs:catalog_add', args=[preset.slug]))
        imported = Song.objects.get(owner=self.member, title=preset.title, artist=preset.artist)
        self.assertEqual(imported.content, old_sheet)

        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse('songs:admin_presets')), 'Creep')
        editor = self.client.get(preset.get_absolute_url())
        self.assertContains(editor, 'Edit preset song')
        self.assertContains(editor, 'Show in preset library')
        response = self.client.post(preset.get_absolute_url(), {
            'title': preset.title, 'artist': preset.artist, 'original_key': 'A',
            'content': 'C       G\nMorning road', 'is_published': 'on',
            'sheet_input_mode': 'ascii',
        })
        self.assertRedirects(response, preset.get_absolute_url())
        preset.refresh_from_db()
        self.assertEqual(preset.content, '[C]Morning [G]road')
        imported.refresh_from_db()
        self.assertEqual(imported.content, old_sheet)

        self.client.force_login(self.other)
        self.assertContains(self.client.get(reverse('songs:catalog')), preset.title)
        self.client.post(reverse('songs:catalog_add', args=[preset.slug]))
        new_import = Song.objects.get(owner=self.other, title=preset.title, artist=preset.artist)
        self.assertEqual(new_import.content, preset.content)
        self.assertEqual(new_import.original_key, 'A')

    def test_staff_can_create_hide_and_republish_preset(self):
        self.client.force_login(self.admin)
        create = reverse('songs:admin_preset_create')
        self.assertContains(self.client.get(create), 'Add preset song')
        response = self.client.post(create, {
            'title': 'Practice song', 'artist': 'Test artist', 'original_key': 'C',
            'content': '[C]First line\n[G]Second line',
        })
        preset = PresetSong.objects.get(title='Practice song')
        self.assertRedirects(response, preset.get_absolute_url())
        self.assertFalse(preset.is_published)
        self.assertContains(self.client.get(reverse('songs:admin_presets')), 'Hidden')

        self.client.force_login(self.member)
        self.assertNotContains(self.client.get(reverse('songs:catalog')), 'Practice song')
        self.assertEqual(self.client.post(reverse('songs:catalog_add', args=[preset.slug])).status_code, 404)

        self.client.force_login(self.admin)
        self.assertRedirects(self.client.post(preset.get_absolute_url(), {
            'title': preset.title, 'artist': preset.artist, 'original_key': 'C',
            'content': preset.content, 'is_published': 'on',
        }), preset.get_absolute_url())
        self.client.force_login(self.member)
        self.assertContains(self.client.get(reverse('songs:catalog')), 'Practice song')

    def test_preset_editor_requires_staff(self):
        preset = PresetSong.objects.first()
        urls = [reverse('songs:admin_presets'), reverse('songs:admin_preset_create'), preset.get_absolute_url()]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)
        self.client.logout()
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 302)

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
        self.assertContains(self.client.get(reverse('songs:edit', args=[self.song.pk])), 'id="undo-song-edit"')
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

    def test_chart_slider_and_capo_menu_keep_saved_key_fixed(self):
        self.member.preferred_accidentals = 'flats'
        self.member.save()
        response = self.client.get(self.song.get_absolute_url(), {'shift': 1, 'capo': 0})
        self.assertContains(response, 'data-chord="Db"')
        self.assertContains(response, '<section class="song-reader"')
        self.assertContains(response, '<div class="reader-meta"><span>Key:</span><strong>C</strong></div>', html=True)
        self.assertContains(response, 'name="shift" type="range"')
        self.assertContains(response, '<option value="0" selected>No Fret</option>', html=True)
        self.assertNotContains(response, 'Suggested capo frets')
        self.assertNotContains(response, 'Custom…')
        self.assertNotContains(response, '>Apply<')
        self.assertIn(0, response.context['capo_options'])
        self.assertEqual(list(response.context['capo_options']), list(range(13)))
        self.assertContains(response, '<option value="12">Fret 12</option>', html=True)
        with_capo = self.client.get(self.song.get_absolute_url(), {'shift': 1, 'capo': 3})
        self.assertContains(with_capo, 'data-chord="Bb"')
        self.assertEqual(with_capo.context['capo'], 3)
        invalid = self.client.get(self.song.get_absolute_url(), {'shift': 999, 'capo': -5})
        self.assertEqual(invalid.context['offset'], 0)
        self.assertEqual(invalid.context['capo'], 0)
        self.assertContains(self.client.get(reverse('songs:edit', args=[self.song.pk])), 'name="original_key"')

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

    def test_custom_diagram_keeps_multiple_dots_on_one_fret(self):
        url = reverse('songs:diagrams')
        data = {'chord': 'F', 'name': 'Shared fret', 'strings': '1,1,1,x,x,x', 'fingers': '1,2,3,0,0,0'}
        self.assertRedirects(self.client.post(url, data), url)
        diagram = ChordDiagram.objects.get(owner=self.member, name='Shared fret')
        self.assertEqual(diagram.strings, [1, 1, 1, -1, -1, -1])
        self.assertEqual(diagram.fingers, [1, 2, 3, 0, 0, 0])
        saved = self.client.get(url).context['diagram_data']['saved']
        self.assertIn({'chord': 'F', 'name': 'Shared fret', 'strings': diagram.strings,
                       'fingers': diagram.fingers, 'barre_fret': None,
                       'barre_from': None, 'barre_to': None}, saved)

    def test_auto_scroll_requires_duration_and_uses_bpm_bounds(self):
        page = self.client.get(self.song.get_absolute_url())
        self.assertContains(page, '<button class="button button-secondary scroll-toggle" type="button" disabled>Start auto-scroll</button>', html=True)
        self.assertContains(page, 'class="scroll-speed" type="range" min="40" max="240"')
        self.assertContains(page, 'Add a duration (30–1800 seconds) to enable auto-scroll.')
        response = self.client.post(reverse('songs:edit', args=[self.song.pk]), self.data(duration_seconds=120, tempo_bpm=100))
        self.assertEqual(response.status_code, 302)
        page = self.client.get(self.song.get_absolute_url())
        self.assertContains(page, '<button class="button button-secondary scroll-toggle" type="button">Start auto-scroll</button>', html=True)
        self.assertContains(page, 'data-duration="120"')
        self.assertContains(page, '<output class="scroll-speed-value" for="scroll-speed">100 BPM</output>', html=True)
        self.assertContains(page, 'Paced over 120 seconds.')
        invalid = self.client.post(reverse('songs:edit', args=[self.song.pk]), self.data(duration_seconds=29, tempo_bpm=241))
        self.assertIn('duration_seconds', invalid.context['form'].errors)
        self.assertIn('tempo_bpm', invalid.context['form'].errors)
        zero_duration = self.client.post(reverse('songs:edit', args=[self.song.pk]), self.data(duration_seconds=0, tempo_bpm=39))
        self.assertIn('duration_seconds', zero_duration.context['form'].errors)
        self.assertIn('tempo_bpm', zero_duration.context['form'].errors)

    def test_play_song_stage_view_respects_ownership_transpose_and_duration(self):
        detail = self.client.get(self.song.get_absolute_url(), {'shift': 2, 'capo': 2})
        stage_url = reverse('songs:stage', args=[self.song.pk])
        self.assertContains(detail, f'href="{stage_url}?shift=2&amp;capo=2"')
        stage = self.client.get(stage_url, {'shift': 2, 'capo': 2})
        self.assertEqual(stage.status_code, 200)
        self.assertContains(stage, 'Song Stage View')
        self.assertContains(stage, 'Key D')
        self.assertContains(stage, 'Capo 2')
        self.assertContains(stage, 'data-chord="C"')
        self.assertContains(stage, '<button class="scroll-toggle" type="button" disabled>Start auto-scroll</button>', html=True)
        self.song.duration_seconds = 180
        self.song.save(update_fields=['duration_seconds'])
        stage_ready = self.client.get(stage_url)
        self.assertContains(stage_ready, '<button class="scroll-toggle" type="button">Start auto-scroll</button>', html=True)
        self.assertContains(stage_ready, 'data-duration="180"')
        draft = Song.objects.create(owner=self.member, title='Empty draft', content='')
        self.assertRedirects(self.client.get(reverse('songs:stage', args=[draft.pk])), draft.get_absolute_url())
        self.assertEqual(self.client.get(reverse('songs:stage', args=[self.private.pk])).status_code, 404)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(stage_url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(stage_url).status_code, 302)
