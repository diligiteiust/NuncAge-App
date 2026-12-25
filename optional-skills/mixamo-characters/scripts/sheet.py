"""Shows every expression from faces.py on the face, to check them at a glance.

python3 scripts/sheet.py face2.png face.webp out.png
"""
import sys

from PIL import Image

face, drawn, out = sys.argv[1:]
face = Image.open(face).convert("RGB").resize((512, 512))
drawn = Image.open(drawn).convert("RGBA")
tile = drawn.width // 4
sheet = Image.new("RGB", (2560, 1536))
sheet.paste(face, (0, 0))
place = 1
for n in range(15):
    one = drawn.crop((n % 4 * tile, n // 4 * tile, n % 4 * tile + tile, n // 4 * tile + tile)).resize((512, 512))
    if one.getchannel("A").getbbox():
        with_it = face.copy()
        with_it.paste(one, mask=one)
        sheet.paste(with_it, (place % 5 * 512, place // 5 * 512))
        place += 1
sheet.resize((1500, 900)).save(out)
