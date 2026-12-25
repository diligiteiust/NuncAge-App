"""Puts a new picture into a finished model and leaves everything else as it is.

python3 scripts/recolor.py body.glb picture.png out.glb [quality]
"""
import io
import json
import struct
import sys

from PIL import Image

source, picture, out, *quality = sys.argv[1:]
raw = open(source, "rb").read()
length = struct.unpack("<I", raw[12:16])[0]
about = json.loads(raw[20:20 + length])
start = 20 + length + 8
packed = io.BytesIO()
Image.open(picture).convert("RGB").save(packed, "WEBP", quality=int(quality[0]) if quality else 85, method=6)
which = about["images"][0]["bufferView"]
body = b""
for i, view in enumerate(about["bufferViews"]):
    begin = start + view.get("byteOffset", 0)
    part = packed.getvalue() if i == which else raw[begin:begin + view["byteLength"]]
    body += b"\0" * (-len(body) % 4)
    view["byteOffset"], view["byteLength"] = len(body), len(part)
    body += part
body += b"\0" * (-len(body) % 4)
about["buffers"][0]["byteLength"] = len(body)
text = json.dumps(about, separators=(",", ":")).encode()
text += b" " * (-len(text) % 4)
with open(out, "wb") as file:
    file.write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(body)))
    file.write(struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(body), b"BIN\0") + body)
print("RECOLOR", len(raw), "->", 28 + len(text) + len(body), "bytes")
