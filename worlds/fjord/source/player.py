from base64 import b64encode
from io import BytesIO
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
FILMS = {
    "shore": ("fjord-wide", "great-crow-32x9"),
    "wings": ("wings", "wing-study"),
    "witness": ("witness", "witness-study"),
}
LOCAL = "body{background:#090e15;color:#e4ecf8;display:grid;min-height:100dvh;align-content:center}main{width:min(100%,141dvh);margin:auto}@media(min-width:800px){main:has(figure[data-view=wide],figure[data-view=pair]){width:min(100%,274dvh)}main:has(figure[data-view=ultra]){width:min(100%,190dvh)}}"


def uri(data, kind):
    return f"data:{kind};base64," + b64encode(data).decode("ascii")


def poster(name, size):
    with Image.open(ROOT / "frames" / f"{name}.png") as image:
        buf = BytesIO()
        image.thumbnail((size, size), Image.Resampling.LANCZOS)
        image.save(buf, format="JPEG", subsampling=0, quality=94)
    return uri(buf.getvalue(), "image/jpeg")


def create(inline, output):
    html = (ROOT / "source" / "player.html").read_text()
    for view, (movie, image) in FILMS.items():
        src = (
            uri((ROOT / "drafts" / f"{view}-inline.mp4").read_bytes(), "video/mp4")
            if inline
            else f"{movie}.mp4"
        )
        thumb = poster(image, 2240 if view == "shore" else 1344)
        html = html.replace(f"@{view.upper()}_POSTER@", thumb).replace(
            f"@{view.upper()}_MOVIE@", src
        )
    html = html.replace("@STYLE@", "" if inline else LOCAL).replace(
        "@DETAIL_FPS@", "30" if inline else "60"
    )
    output.write_text(html)


if __name__ == "__main__":
    create(True, ROOT / "inline.html")
    create(False, ROOT / "review.html")
