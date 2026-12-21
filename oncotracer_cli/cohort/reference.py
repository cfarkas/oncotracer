"""The reference is data only. Verify every byte before decoding any arrays."""

import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

FILENAME = "oncotracer-cohort-v1.npz"
SHA256 = "f2ccbbc8eaf0a71cd0ab17bc7ab996a2e89772ecb86db7530bf715016dbc6478"
SIZE = 131448481
URL = "https://github.com/cfarkas/oncotracer/releases/download/cohort-reference-v1/" + FILENAME


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def check(path):
    if path.stat().st_size != SIZE or sha256(path) != SHA256:
        raise ValueError(f"Reference checksum mismatch for {path}. Supply an intact {FILENAME}.")
    return path


def resolve(model=None):
    if model:
        return check(Path(model).expanduser())
    root = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "oncotracer" / "cohort"
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = root / FILENAME
    if target.exists():
        return check(target)
    with NamedTemporaryFile(dir=root, delete=False) as handle:
        tmp = Path(handle.name)
        try:
            with urlopen(URL, timeout=90) as source:
                for block in iter(lambda: source.read(1 << 20), b""):
                    handle.write(block)
                    if handle.tell() > SIZE:
                        raise ValueError("Unexpected reference size")
            handle.close()
            check(tmp)
            tmp.replace(target)
        finally:
            tmp.unlink(missing_ok=True)
    return target


def load(path):
    import numpy as np
    from .counts import index_reference

    with np.load(path, allow_pickle=False) as z:
        if str(z["schema"]) != "oncotracer.cohort.v1":
            raise ValueError("Incompatible reference schema")
        return index_reference(dict(z))
