import hashlib
import json
from pathlib import Path

folder = Path(__file__).resolve().parents[1] / "inputs"
inputs = json.loads((folder / "files.json").read_text())
if len(inputs) != 7:
    raise ValueError("Expected one sky and six stone maps")
for name, meta in inputs.items():
    asset = folder / name
    if not meta["creator"] or meta["license"] != "CC0-1.0":
        raise ValueError(f"Check rights for {name}")
    if asset.stat().st_size != meta["size"]:
        raise ValueError(f"Wrong file size for {name}")
    with asset.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != meta["sha256"]:
            raise ValueError(f"Wrong digest for {name}")
    print("Verified", name)
