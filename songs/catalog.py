"""Curated song metadata and editable, simplified guitar arrangements."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CatalogSong:
    slug: str
    title: str
    artist: str
    year: int
    release_group_id: str

    @property
    def source_url(self):
        return f'https://musicbrainz.org/release-group/{self.release_group_id}'

    @property
    def chord_source_url(self):
        artist = 'ed-sheeran' if self.artist == 'Ed Sheeran' else 'radiohead'
        return f'https://gtr.institute/songs/{artist}/{self.slug.removeprefix(artist + "-")}'

    @property
    def key(self):
        return CATALOG_CHARTS[self.slug][0]

    @property
    def tempo_bpm(self):
        return CATALOG_CHARTS[self.slug][1]

    @property
    def duration_seconds(self):
        return CATALOG_CHARTS[self.slug][2]

    @property
    def content(self):
        sections = CATALOG_CHARTS[self.slug][3]
        lines = ['Simplified guitar chords. Add your lyrics in Edit song.', '']
        for name, chords in sections:
            lines.extend((name, '  '.join(f'[{chord}]' for chord in chords), ''))
        return '\n'.join(lines).strip()


# Key roots match the Song model; minor tonality is shown by the chord names.
# These are short practice patterns, not transcriptions of complete arrangements.
CATALOG_CHARTS = {
    'ed-sheeran-the-a-team': ('A', 85, 258, (('Verse', ('A', 'E/G#', 'F#m', 'D')), ('Pre-Chorus', ('Bm', 'D', 'A', 'E/G#')), ('Chorus', ('F#m', 'D', 'A')))),
    'ed-sheeran-thinking-out-loud': ('D', 79, 281, (('Verse', ('D', 'D/F#', 'G', 'A')), ('Pre-Chorus', ('Em', 'A', 'D')), ('Chorus', ('G', 'A', 'D', 'D/F#')))),
    'ed-sheeran-photograph': ('E', 108, 259, (('Verse', ('E', 'C#m', 'B', 'A')), ('Pre-Chorus', ('C#m', 'A', 'E', 'B')), ('Chorus', ('E', 'B', 'C#m', 'A')))),
    'ed-sheeran-castle-on-the-hill': ('D', 135, 261, (('Verse', ('D', 'G', 'Bm', 'A')), ('Pre-Chorus', ('G', 'A', 'D')), ('Chorus', ('D', 'G', 'Bm', 'A')))),
    'ed-sheeran-shape-of-you': ('C#', 96, 234, (('Verse', ('C#m', 'F#m', 'A', 'B')), ('Pre-Chorus', ('C#m', 'F#m', 'A', 'B')), ('Chorus', ('C#m', 'F#m', 'A', 'B')))),
    'ed-sheeran-perfect': ('Ab', 97, 263, (('Verse', ('Ab', 'Fm', 'Db', 'Eb')), ('Pre-Chorus', ('Ab', 'Fm', 'Db', 'Eb')), ('Chorus', ('Fm', 'Db', 'Ab', 'Eb')))),
    'radiohead-creep': ('G', 92, 239, (('Verse', ('G', 'B', 'C', 'Cm')), ('Chorus', ('G', 'B', 'C', 'Cm')))),
    'radiohead-high-and-dry': ('E', 88, 257, (('Verse', ('F#m', 'Asus2', 'E', 'Esus4')), ('Chorus', ('F#m', 'Asus2', 'E')))),
    'radiohead-fake-plastic-trees': ('A', 74, 291, (('Verse', ('A', 'Asus4', 'D', 'E')), ('Chorus', ('Bm', 'A', 'Bm', 'A')))),
    'radiohead-paranoid-android': ('G', 82, 384, (('Opening', ('Cm', 'Eb', 'F', 'Eb')), ('Verse', ('Gm', 'Bb', 'Cm', 'Eb')), ('Louder section', ('Gm', 'Dm', 'E')))),
    'radiohead-karma-police': ('A', 75, 264, (('Verse', ('Am', 'D/F#', 'Em', 'G')), ('Chorus', ('C', 'D', 'G', 'F#7')), ('Outro', ('Bm', 'D', 'G', 'E7')))),
    'radiohead-no-surprises': ('F', 76, 229, (('Verse', ('F', 'Bb', 'Gm', 'C')), ('Chorus', ('Gm', 'C', 'Gm', 'C')), ('Outro', ('F', 'Bbm', 'F')))),
}


CATALOG_GROUPS = (
    {
        'artist': 'Ed Sheeran',
        'artist_url': 'https://musicbrainz.org/artist/b8a7c51f-362c-4dcb-a259-bc6e0095f0a6',
        'songs': (
            CatalogSong('ed-sheeran-the-a-team', 'The A Team', 'Ed Sheeran', 2011, '7a2d6eb5-3faf-4801-84a5-53bf55c82f2b'),
            CatalogSong('ed-sheeran-thinking-out-loud', 'Thinking Out Loud', 'Ed Sheeran', 2014, '9c3f6f2c-b5f7-4711-9a8d-16457e791f30'),
            CatalogSong('ed-sheeran-photograph', 'Photograph', 'Ed Sheeran', 2015, 'b40edefe-b535-494e-8206-2b587f80f56d'),
            CatalogSong('ed-sheeran-castle-on-the-hill', 'Castle on the Hill', 'Ed Sheeran', 2017, '7778e440-1561-4c07-b928-77d0a13d7788'),
            CatalogSong('ed-sheeran-shape-of-you', 'Shape of You', 'Ed Sheeran', 2017, 'c4c16161-d211-4c71-99af-cc344d99c69d'),
            CatalogSong('ed-sheeran-perfect', 'Perfect', 'Ed Sheeran', 2017, 'ff22289f-9988-4e52-8f1d-b5130e82fad2'),
        ),
    },
    {
        'artist': 'Radiohead',
        'artist_url': 'https://musicbrainz.org/artist/a74b1b7f-71a5-4011-9441-d0b5e4122711',
        'songs': (
            CatalogSong('radiohead-creep', 'Creep', 'Radiohead', 1992, 'c5bc370b-95c2-3634-bb89-51bb2dce97c3'),
            CatalogSong('radiohead-high-and-dry', 'High & Dry', 'Radiohead', 1995, '96838f33-94ec-3d55-9147-f158e2247bf3'),
            CatalogSong('radiohead-fake-plastic-trees', 'Fake Plastic Trees', 'Radiohead', 1995, '78690342-5a02-382c-9778-6b1c3dd741a2'),
            CatalogSong('radiohead-paranoid-android', 'Paranoid Android', 'Radiohead', 1997, '1f4d4fe7-ddb0-36b8-8fd9-283d40190c3b'),
            CatalogSong('radiohead-karma-police', 'Karma Police', 'Radiohead', 1997, 'd8758f15-65c9-3f34-baf9-475b30755e2b'),
            CatalogSong('radiohead-no-surprises', 'No Surprises', 'Radiohead', 1997, 'e263349d-6dc2-3cba-864a-e28407b2bf2b'),
        ),
    },
)

CATALOG_BY_SLUG = {song.slug: song for group in CATALOG_GROUPS for song in group['songs']}
CATALOG_BY_NAME = {(song.title.casefold(), song.artist.casefold()): song for song in CATALOG_BY_SLUG.values()}
