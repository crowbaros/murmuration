import json
from base64 import b64encode
from io import BytesIO
from pathlib import Path

from PIL import Image

root = Path(__file__).resolve().parents[1]
items = [
    (
        "great-crow-16x9",
        "Formation",
        "Thousands of crows forming a great crow above a fjord.",
    ),
    (
        "waterfall",
        "Waterfall",
        "The river drops over a ledge on the far shore into a pool of spray.",
    ),
    ("wing-study", "Wings", "The two wings separate above the inlet."),
    (
        "witness-study",
        "Witness",
        "The Witness banks and reveals a single cyan feather.",
    ),
    ("blue-hour-16x9", "Blue hour", "Quiet water between snow and dark trees."),
]


def jpg(im, width):
    buffer = BytesIO()
    copy = im.copy()
    copy.thumbnail((width, width), Image.Resampling.LANCZOS)
    copy.save(buffer, format="JPEG", quality=94, subsampling=0)
    return "data:image/jpeg;base64," + b64encode(buffer.getvalue()).decode("ascii")


nav = []
images = []
for name, title, description in items:
    with Image.open(root / "frames" / f"{name}.png") as im:
        nav.append(
            f'<button type="button"><img src="{jpg(im, 280)}" alt=""><span>{title}</span></button>'
        )
        images.append({"src": jpg(im, 2400), "alt": description})
template = (root / "source" / "gallery.html").read_text()
page = template.replace("@BUTTONS@", "".join(nav)).replace(
    "@IMAGES@", json.dumps(images)
)
(root / "gallery.html").write_text(page)
