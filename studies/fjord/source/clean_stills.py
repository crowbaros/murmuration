from pathlib import Path
from struct import unpack_from

from PIL import Image

root = Path(__file__).resolve().parents[1]
signature = b"\x89PNG\r\n\x1a\n"


def clean(path):
    with Image.open(path) as image:
        if "File" not in image.info:
            return False
    data = path.read_bytes()
    if data[:8] != signature:
        raise ValueError(path.name)
    offset = 8
    dest = path.with_suffix(".part.png")
    with dest.open("wb") as output:
        output.write(signature)
        while offset < len(data):
            size, kind = unpack_from(">I4s", data, offset)
            end = offset + size + 12
            if end > len(data):
                raise ValueError(path.name)
            remove = False
            if kind in [b"iTXt", b"zTXt", b"tEXt"]:
                key = data[offset + 8 : offset + 8 + size].split(b"\0", 1)[0]
                remove = key in {
                    b"File",
                    b"Date",
                    b"Time",
                    b"RenderTime",
                } or key.startswith(b"cycles.")
            if not remove:
                output.write(data[offset:end])
            offset = end
    with Image.open(dest) as image:
        assert "File" not in image.info
        image.verify()
    dest.replace(path)
    return True


def main():
    for directory in ["frames", "review"]:
        for path in sorted((root / directory).glob("*.png")):
            if clean(path):
                print("Cleared render paths and timing", path.name)


if __name__ == "__main__":
    main()
