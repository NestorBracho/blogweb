"""
Makes the font files in static/fonts/, which the site serves itself, from the original fonts:

Poppins and Roboto Mono, cut down to the characters of Google Fonts' "latin" subset, which covers English and Spanish
(á é í ó ú ñ ü ¿ ¡ « » — …), and to the weights and styles the stylesheets use.

The originals are downloaded at a fixed version from the google/fonts repository (the files Google Fonts serves).
Their licenses are copied next to the fonts.

Run it again after adding a weight below. fontTools is not one of the site's dependencies,
so run the script with it alongside, for example with uv:

    uv run --no-project --with fonttools==4.66.1 --with brotli==1.2.0 python tools/subset_fonts.py
"""

import io
import urllib.request
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

STATIC = Path(__file__).resolve().parent.parent / 'static'
FONTS = STATIC / 'fonts'

GOOGLE_FONTS = 'https://raw.githubusercontent.com/google/fonts/45e3d5269e4a17d823f6d84470bc084dc5ae46f6/ofl/'

LATIN = subset.parse_unicodes(
    'U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,'
    'U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD'
)

# Original in google/fonts: file in static/fonts/. Poppins is used at 400, 500 (navigation), 600 (buttons, labels)
# and 700 (bold text), never in italics: <em> is in Roboto Mono.
POPPINS = {
    'poppins/Poppins-Regular.ttf': 'poppins/poppins-400.woff2',
    'poppins/Poppins-Medium.ttf': 'poppins/poppins-500.woff2',
    'poppins/Poppins-SemiBold.ttf': 'poppins/poppins-600.woff2',
    'poppins/Poppins-Bold.ttf': 'poppins/poppins-700.woff2',
}
ROBOTO_MONO = {
    'robotomono/RobotoMono[wght].ttf': 'roboto-mono/roboto-mono.woff2',
    'robotomono/RobotoMono-Italic[wght].ttf': 'roboto-mono/roboto-mono-italic.woff2',
}
# Roboto Mono is a variable font. Nothing on the site is lighter than 400, so its lighter weights are left out.
ROBOTO_MONO_WEIGHTS = (400, 700)


def main():
    for original, path in POPPINS.items():
        save(cut(TTFont(io.BytesIO(download(GOOGLE_FONTS + original)), recalcTimestamp=False), LATIN), path)
    for original, path in ROBOTO_MONO.items():
        font = cut(TTFont(io.BytesIO(download(GOOGLE_FONTS + original)), recalcTimestamp=False), LATIN)
        save(instancer.instantiateVariableFont(font, {'wght': ROBOTO_MONO_WEIGHTS}), path)
    for family, folder in [('poppins', 'poppins'), ('robotomono', 'roboto-mono')]:
        (FONTS / folder / 'OFL.txt').write_bytes(download(f'{GOOGLE_FONTS}{family}/OFL.txt'))


def download(url):
    with urllib.request.urlopen(url) as response:
        return response.read()


def cut(font, codepoints):
    """The font with only the glyphs for these code points."""
    options = subset.Options()
    options.name_IDs = ['*']  # keep the copyright and license notices
    # As in the files Google Fonts serves; without the glyph names Chrome on macOS draws the text slightly differently
    options.glyph_names = True
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=codepoints)
    subsetter.subset(font)
    return font


def save(font, path):
    path = FONTS / path
    path.parent.mkdir(parents=True, exist_ok=True)
    font.flavor = 'woff2'
    font.save(path)
    print(f'{path.relative_to(STATIC.parent)}: {path.stat().st_size / 1024:.1f} KB')


if __name__ == '__main__':
    main()
