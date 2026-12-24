"""Load only the requested apps' images from GMA's pinned source archive."""
import hashlib
import re
import tarfile
import urllib.request
from pathlib import Path
from tempfile import TemporaryDirectory

from .assets import note


_GMA_MEDIA_REV = "a590450a2c0cecac7fd8fa90b2dc7f05842f42db"
# Source folder, count, file size cap, aggregate size, filename digest, ordered content digest.
_GMA_MEDIA = {
    "mall": (
        "mall_meituan/images/mall", 132, 7_100_000, 45_387_173,
        "08f8ab71910440a7dc746eacf29008133a58fec6cd83eb46a7bb42e6f7c5a9cc",
        "a2dd1482b4cbd7de90859e990ba7dae86ea8d52eb48524e4547b5782dec4e565",
    ),
    "xiaoshiliu": (
        "xiaoshiliu/images", 253, 1_100_000, 171_076_112,
        "ded1926d28c114cd0a1e1957410c1c7469a89985e02f0857511c36a716c66a38",
        "616ffedc8b782c3bab2e6f79705652aeab0e9c4f3b65c7e3ed87f951de856568",
    ),
}


def _gma_check_media(folder, key):
    _, count, maximum, total, names_hash, data_hash = _GMA_MEDIA[key]
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("Unexpected GMA media folder for " + key)
    names = sorted(f.name for f in folder.iterdir())
    if len(names) != count or hashlib.sha256("\n".join(names).encode()).hexdigest() != names_hash:
        raise ValueError("GMA media filenames differ from the locked set for " + key)
    hashes = hashlib.sha256()
    for name in names:
        path = folder / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
            raise ValueError("Unexpected GMA picture for " + key)
        data = path.read_bytes()
        total -= len(data)
        hashes.update(hashlib.sha256(data).digest())
    if total or hashes.hexdigest() != data_hash:
        raise ValueError("GMA picture content differs from the locked set for " + key)


def _gma_stream_media(stream, folders):
    # Skip unrelated entries without extracting them. No archive-selected directory or link is created.
    root = "GMA-" + _GMA_MEDIA_REV + "/src/gma/apps/seed_data/"
    prefixes = {root + _GMA_MEDIA[key][0] + "/": key for key in folders}
    remaining = {key: _GMA_MEDIA[key][1] for key in folders}
    budgets = {key: _GMA_MEDIA[key][3] for key in folders}
    with tarfile.open(fileobj=stream, mode="r|gz", bufsize=262144) as tree:
        for member in tree:
            if member.offset > 750_000_000:
                raise ValueError("Unexpected GMA source archive layout")
            for prefix, key in prefixes.items():
                if not member.name.startswith(prefix):
                    continue
                name = member.name[len(prefix):]
                if (not re.fullmatch(r"[A-Za-z0-9_-]+\.(?:png|jpg|webp|jpeg)", name)
                        or not member.isfile() or member.size > _GMA_MEDIA[key][2]
                        or member.size > budgets[key] or not remaining[key]):
                    raise ValueError("Invalid GMA picture for " + key)
                with (folders[key] / name).open("xb") as output:
                    output.write(tree.extractfile(member).read())
                remaining[key] -= 1
                budgets[key] -= member.size
            if not any(remaining.values()):
                break
    for key, folder in folders.items():
        _gma_check_media(folder, key)


def gma_preload_media(cache, keys, offline=False):
    """Prepare a combined selection with at most one source-archive request."""
    paths = {key: cache / ("gma-" + key) / _GMA_MEDIA[key][-1] for key in keys if key in _GMA_MEDIA}
    missing = []
    for key, path in paths.items():
        if path.exists():
            _gma_check_media(path, key)
        elif offline:
            raise FileNotFoundError("Offline cache miss for GMA " + key + " pictures")
        else:
            missing.append(key)
    if missing:
        cache.mkdir(parents=True, exist_ok=True)
        note("Streaming the locked GMA source archive for " + ", ".join(missing) + " pictures")
        with TemporaryDirectory(dir=cache) as base:
            folders = {key: Path(base) / key for key in missing}
            for folder in folders.values():
                folder.mkdir()
            url = "https://codeload.github.com/Tongyi-Zhiwen/GMA/tar.gz/" + _GMA_MEDIA_REV
            with urllib.request.urlopen(url, timeout=180) as stream:
                _gma_stream_media(stream, folders)
            for key, folder in folders.items():
                dest = paths[key]
                dest.parent.mkdir(exist_ok=True)
                if dest.exists():
                    _gma_check_media(dest, key)
                else:
                    folder.rename(dest)
    return paths


def gma_media(cache, key, offline=False):
    return gma_preload_media(cache, (key,), offline)[key]
