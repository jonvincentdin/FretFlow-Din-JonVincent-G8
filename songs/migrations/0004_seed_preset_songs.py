"""Keep the original twelve browse songs when moving the catalog to the database."""

from django.db import migrations


# Frozen seed data. Later admin edits live in the database and are never reseeded.
PRESETS = (
    ('ed-sheeran-the-a-team', 'The A Team', 'Ed Sheeran', 2011, '7a2d6eb5-3faf-4801-84a5-53bf55c82f2b', 'A', 85, (('Verse', 'A E/G# F#m D'), ('Pre-Chorus', 'Bm D A E/G#'), ('Chorus', 'F#m D A'))),
    ('ed-sheeran-thinking-out-loud', 'Thinking Out Loud', 'Ed Sheeran', 2014, '9c3f6f2c-b5f7-4711-9a8d-16457e791f30', 'D', 79, (('Verse', 'D D/F# G A'), ('Pre-Chorus', 'Em A D'), ('Chorus', 'G A D D/F#'))),
    ('ed-sheeran-photograph', 'Photograph', 'Ed Sheeran', 2015, 'b40edefe-b535-494e-8206-2b587f80f56d', 'E', 108, (('Verse', 'E C#m B A'), ('Pre-Chorus', 'C#m A E B'), ('Chorus', 'E B C#m A'))),
    ('ed-sheeran-castle-on-the-hill', 'Castle on the Hill', 'Ed Sheeran', 2017, '7778e440-1561-4c07-b928-77d0a13d7788', 'D', 135, (('Verse', 'D G Bm A'), ('Pre-Chorus', 'G A D'), ('Chorus', 'D G Bm A'))),
    ('ed-sheeran-shape-of-you', 'Shape of You', 'Ed Sheeran', 2017, 'c4c16161-d211-4c71-99af-cc344d99c69d', 'C#', 96, (('Verse', 'C#m F#m A B'), ('Pre-Chorus', 'C#m F#m A B'), ('Chorus', 'C#m F#m A B'))),
    ('ed-sheeran-perfect', 'Perfect', 'Ed Sheeran', 2017, 'ff22289f-9988-4e52-8f1d-b5130e82fad2', 'Ab', 97, (('Verse', 'Ab Fm Db Eb'), ('Pre-Chorus', 'Ab Fm Db Eb'), ('Chorus', 'Fm Db Ab Eb'))),
    ('radiohead-creep', 'Creep', 'Radiohead', 1992, 'c5bc370b-95c2-3634-bb89-51bb2dce97c3', 'G', 92, (('Verse', 'G B C Cm'), ('Chorus', 'G B C Cm'))),
    ('radiohead-high-and-dry', 'High & Dry', 'Radiohead', 1995, '96838f33-94ec-3d55-9147-f158e2247bf3', 'E', 88, (('Verse', 'F#m Asus2 E Esus4'), ('Chorus', 'F#m Asus2 E'))),
    ('radiohead-fake-plastic-trees', 'Fake Plastic Trees', 'Radiohead', 1995, '78690342-5a02-382c-9778-6b1c3dd741a2', 'A', 74, (('Verse', 'A Asus4 D E'), ('Chorus', 'Bm A Bm A'))),
    ('radiohead-paranoid-android', 'Paranoid Android', 'Radiohead', 1997, '1f4d4fe7-ddb0-36b8-8fd9-283d40190c3b', 'G', 82, (('Opening', 'Cm Eb F Eb'), ('Verse', 'Gm Bb Cm Eb'), ('Louder section', 'Gm Dm E'))),
    ('radiohead-karma-police', 'Karma Police', 'Radiohead', 1997, 'd8758f15-65c9-3f34-baf9-475b30755e2b', 'A', 75, (('Verse', 'Am D/F# Em G'), ('Chorus', 'C D G F#7'), ('Outro', 'Bm D G E7'))),
    ('radiohead-no-surprises', 'No Surprises', 'Radiohead', 1997, 'e263349d-6dc2-3cba-864a-e28407b2bf2b', 'F', 76, (('Verse', 'F Bb Gm C'), ('Chorus', 'Gm C Gm C'), ('Outro', 'F Bbm F'))),
)


def seed_presets(apps, schema_editor):
    PresetSong = apps.get_model('songs', 'PresetSong')
    for slug, title, artist, year, release_id, key, bpm, sections in PRESETS:
        lines = ['Simplified guitar chords. Add your lyrics in Edit song.', '']
        for name, chords in sections:
            lines.extend((name, '  '.join(f'[{chord}]' for chord in chords.split()), ''))
        artist_slug = 'ed-sheeran' if artist == 'Ed Sheeran' else 'radiohead'
        PresetSong.objects.get_or_create(slug=slug, defaults={
            'title': title,
            'artist': artist,
            'year': year,
            'original_key': key,
            'tempo_bpm': bpm,
            'content': '\n'.join(lines).strip(),
            'source_url': f'https://musicbrainz.org/release-group/{release_id}',
            'chord_source_url': f'https://gtr.institute/songs/{artist_slug}/{slug.removeprefix(artist_slug + "-")}',
            'is_published': True,
        })


class Migration(migrations.Migration):
    dependencies = [('songs', '0003_presetsong')]

    operations = [migrations.RunPython(seed_presets, migrations.RunPython.noop)]
