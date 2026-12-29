"""Local Studio defaults. A scene, its sky and its output choices never go here."""

import json
import os
import stat
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from tempfile import NamedTemporaryFile

from scene import ILLUSTRATIONS


@dataclass(frozen=True)
class Comfort:
    gentle: bool = False
    speed: int = 100
    fixed: bool = False
    natural: bool = False
    exclude: frozenset[str] = frozenset()
    dim: bool = False
    highlights: int = 100
    soft_light: bool = False

    @classmethod
    def decode(cls, data):
        def distinct(items):
            settings = dict(items)
            if len(settings) != len(items):
                raise ValueError
            return settings

        try:
            settings = json.loads(data.decode("utf-8"), object_pairs_hook=distinct)
        except RecursionError as error:
            raise ValueError from error
        version = settings.pop("version", None) if isinstance(settings, dict) else None
        if (
            type(version) is not int
            or version != 1
            or set(settings) != {f.name for f in fields(cls)}
        ):
            raise ValueError
        skip = settings["exclude"]
        if (
            not isinstance(skip, list)
            or any(not isinstance(name, str) or name not in ILLUSTRATIONS for name in skip)
            or len(set(skip)) != len(skip)
        ):
            raise ValueError
        settings["exclude"] = frozenset(skip)
        result = cls(**settings)
        switches = (result.gentle, result.fixed, result.natural, result.dim, result.soft_light)
        if (
            any(type(v) is not bool for v in switches)
            or type(result.speed) is not int
            or not 25 <= result.speed <= 100
            or type(result.highlights) is not int
            or not 1 <= result.highlights <= 100
        ):
            raise ValueError
        return result


def location():
    config = Path(os.environ.get("XDG_CONFIG_HOME", ""))
    if not config.is_absolute():
        config = Path.home() / ".config"
    path = config / "murmuration" / "studio-comfort.json"
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return path
    if not stat.S_ISREG(mode):
        raise OSError("Expected a regular Studio preferences file")
    return path


def load():
    try:
        with location().open("rb") as stream:
            data = stream.read(2049)
    except FileNotFoundError:
        return None
    if len(data) > 2048:
        raise ValueError
    return Comfort.decode(data)


def save(choices):
    """Replace the settings together, only after an explicit Save."""
    path = location()
    data = asdict(choices)
    data["exclude"] = [name for name in ILLUSTRATIONS if name in choices.exclude]
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False) as file:
            temporary = Path(file.name)
            file.write((json.dumps({"version": 1, **data}) + "\n").encode("utf-8"))
        temporary.replace(path)
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


def forget():
    location().unlink(missing_ok=True)
