"""Resolve per-language pixel/sans fonts, download/cache them, and retain licenses."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import tempfile
from urllib.error import URLError
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, urlopen
import zipfile

VARIANTS = ("pixel", "sans")


def profiles(config, path):
    """Validate the optional fonts section of a required mod configuration."""
    if config is None:
        config = {}
    if not isinstance(config, dict) or set(config) - set(VARIANTS):
        raise ValueError(f"{path}: fonts must contain only optional pixel and sans mappings")
    for variant, entry in config.items():
        if entry is None:
            continue
        if (not isinstance(entry, dict) or not {"name", "url"} <= set(entry)
                or set(entry) - {"name", "url", "file"}
                or any(not isinstance(v, str) or not v.strip() or '\n' in v or '\r' in v for v in entry.values())):
            raise ValueError(f"{path}: {variant} requires nonempty name/url strings and an optional file string")
        if "file" in entry:
            member = PurePosixPath(entry["file"])
            if (member.is_absolute() or ".." in member.parts or "\\" in entry["file"]
                    or member.suffix.lower() not in (".ttf", ".otf")):
                raise ValueError(f"{path}: {variant} file must be a relative ZIP member path to a TTF/OTF font, using '/' separators")
        parsed = urlsplit(entry["url"])
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError(f"{path}: {variant} url must be an HTTPS direct download")
    return {variant: config.get(variant) for variant in VARIANTS
            if variant == "pixel" or config.get(variant) is not None}


def download(url, target):
    request = Request(url, headers={"User-Agent": "ZSBT-font-build/1"})
    try:
        with urlopen(request, timeout=60) as response, target.open("wb") as output:
            shutil.copyfileobj(response, output)
    except (OSError, URLError) as error:
        target.unlink(missing_ok=True)
        raise ValueError(f"Font download failed: {url}: {error}") from error


def validate_font(path):
    with path.open("rb") as handle:
        magic = handle.read(4)
    if magic not in (b"OTTO", b"\x00\x01\x00\x00", b"true"):
        raise ValueError(f"{path}: expected a static OTF/TTF font, not an HTML page or another font format")


def license_name(name):
    return PurePosixPath(name).name.lower() in {
        "ofl", "ofl.txt", "license", "license.txt", "license.md", "licence", "licence.txt",
    }


def archive_font(archive, member=None):
    candidates = [name for name in archive.namelist()
                  if PurePosixPath(name).suffix.lower() in (".ttf", ".otf")
                  and not archive.getinfo(name).is_dir() and not name.startswith("__MACOSX/")]
    if member is not None:
        if candidates.count(member) != 1:
            raise ValueError(f"Configured font file {member!r} is missing or duplicated in ZIP; candidates: {', '.join(candidates)}")
        return member
    if len(candidates) != 1:
        raise ValueError(f"Font ZIP requires an explicit file path when it does not contain exactly one font; candidates: {', '.join(candidates)}")
    return candidates[0]


def direct_licenses(url, folder):
    """Recognize licenses beside the font and at the root of a raw GitHub release."""
    parsed = urlsplit(url)
    parent = parsed.path.rsplit("/", 1)[0]
    directories = [parent]
    parts = parsed.path.strip("/").split("/")
    if parsed.netloc == "raw.githubusercontent.com" and len(parts) >= 4:
        directories.insert(0, "/" + "/".join(parts[:3]))
    for directory in dict.fromkeys(directories):
        for name in ("LICENSE.txt", "OFL.txt", "LICENSE", "LICENSE.md"):
            license_url = urlunsplit((parsed.scheme, parsed.netloc, directory + "/" + name, "", ""))
            target = folder / name
            try:
                download(license_url, target)
            except ValueError:
                continue
            content = target.read_bytes()
            if content.strip() and b"<html" not in content[:1024].lower():
                return
            target.unlink()
    raise ValueError(f"No license found for {url}; use an official font archive containing its license")


def resolve(project, variant, entry, official):
    if entry is None:
        font = project.root / "vanilla/languages" / project.locale / Path(official["font"]).name
        if not font.is_file():
            raise ValueError(f"Official font missing: {font}")
        return {"path": font, "name": font.name, "licenses": None, "url": None}
    # Cache identity includes the ZIP selection; it is not a content integrity claim.
    identity = json.dumps(["font-v2", project.locale, entry["url"], entry.get("file")], ensure_ascii=False)
    key = hashlib.sha256(identity.encode()).hexdigest()[:24]
    cache = project.root / "work/fonts" / key
    marker = cache / "ready"
    if marker.exists():
        font = cache / marker.read_text(encoding="utf-8")
        validate_font(font)
        if not (cache / "licenses").is_dir() or not any((cache / "licenses").rglob("*")):
            raise ValueError(f"Incomplete font cache: {cache}; remove it and build again")
        return {"path": font, "name": entry["name"], "licenses": cache / "licenses", "url": entry["url"]}
    cache.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".download-", dir=cache.parent) as temporary:
        folder = Path(temporary)
        payload = folder / "download"
        print(f"Downloading {variant} font: {entry['name']}")
        download(entry["url"], payload)
        licenses = folder / "licenses"
        licenses.mkdir()
        if zipfile.is_zipfile(payload):
            try:
                with zipfile.ZipFile(payload) as archive:
                    selected = archive_font(archive, entry.get("file"))
                    font = folder / ("font" + PurePosixPath(selected).suffix.lower())
                    with archive.open(selected) as source, font.open("wb") as output:
                        shutil.copyfileobj(source, output)
                    for index, name in enumerate(archive.namelist()):
                        if license_name(name):
                            (licenses / f"{index}-{PurePosixPath(name).name}").write_bytes(archive.read(name))
            except zipfile.BadZipFile as error:
                raise ValueError(f"Invalid font archive from {entry['url']}: {error}") from error
            if not any(licenses.iterdir()):
                raise ValueError(f"Font archive has no license: {entry['url']}")
        else:
            if "file" in entry:
                raise ValueError(f"Configured file is only valid for ZIP downloads: {entry['url']}")
            validate_font(payload)
            suffix = ".otf" if payload.read_bytes()[:4] == b"OTTO" else ".ttf"
            font = folder / ("font" + suffix)
            payload.rename(font)
            direct_licenses(entry["url"], licenses)
        validate_font(font)
        payload.unlink(missing_ok=True)
        (folder / "ready").write_text(font.name, encoding="utf-8")
        if cache.exists():
            shutil.rmtree(cache)
        os.replace(folder, cache)
        # TemporaryDirectory's original location no longer exists after the rename.
    return {"path": cache / font.name, "name": entry["name"], "licenses": cache / "licenses", "url": entry["url"]}
