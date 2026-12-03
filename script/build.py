"""Build one language mod with pixel/optional sans choices and install it."""
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile
import zlib

import fonts
from localization import GAME_FIELDS, inspect_translation, read_json, save_report, write_csv


def icon():
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    pixels = b"".join(b"\0" + b"".join(bytes((50, 180, 140)) if 12 <= x < 52 and 12 <= y < 52 else bytes((22, 30, 38)) for x in range(64)) for y in range(64))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b"")


def mod_id(locale):
    return f"ZSBT_{locale}"


def mod_language_id(locale, variant):
    return f"{locale}_modded_{variant}".lower().replace("-", "_")


def format_script(language_id, language_name, locale, font_file, official):
    offsets = ",\n".join(
        f"\t{{x : {item['x']}, y : {item['y']}, linebreak_height : {item['linebreak_height']}}}"
        for item in official["font_offset"]
    )
    lid = json.dumps(language_id)
    name = json.dumps(language_name, ensure_ascii=False)
    csv_file = json.dumps(f"{locale}.csv")
    font = json.dumps(font_file)
    return (
        f"LanguageCreate({lid}, {name}, {csv_file}, {font})\n"
        f"LanguageSetFontSizes({lid}, {json.dumps(official['font_sizes'])})\n"
        f"LanguageSetFontOffsets({lid}, [\n{offsets}\n])\n"
    )


def load_config(project):
    path = project.root / "mods" / project.locale / "config.json"
    if not path.is_file():
        raise ValueError(f"Missing required build configuration: {path}; create it with a nonempty name")

    def mapping(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"{path}: duplicate JSON key: {key!r}")
            result[key] = value
        return result

    try:
        config = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=mapping)
    except json.JSONDecodeError as error:
        raise ValueError(f"{path}: invalid JSON: {error}") from error
    if not isinstance(config, dict) or set(config) - {"name", "fonts"}:
        raise ValueError(f"{path}: expected name and optional fonts")
    name = config.get("name")
    if (not isinstance(name, str) or not name.strip() or name != name.strip()
            or any(ord(character) < 32 for character in name)):
        raise ValueError(f"{path}: name must be a nonempty single-line string without surrounding whitespace")
    return {"name": name, "fonts": fonts.profiles(config.get("fonts"), path)}


def publish(replacements, stage):
    """Replace staged directories with rollback on I/O errors; retain failed recovery."""
    completed = []
    try:
        for index, (source, target) in enumerate(replacements):
            backup = stage / f"backup-{index}"
            existed = target.exists()
            if existed:
                os.replace(target, backup)
            completed.append((target, backup, existed))
            if source is not None:
                os.replace(source, target)
    except OSError as error:
        failed = []
        for target, backup, existed in reversed(completed):
            try:
                if target.exists():
                    shutil.rmtree(target)
                if existed:
                    os.replace(backup, target)
            except OSError:
                failed.append(str(target))
        if failed:
            raise OSError(f"Could not restore {', '.join(failed)}; recovery files retained at {stage}") from error
        shutil.rmtree(stage)
        raise
    shutil.rmtree(stage)


def build(project):
    locale = project.locale
    config = load_config(project)
    data = inspect_translation(project)
    report = save_report(project, data)
    if report["errors"]:
        raise ValueError("Build stopped before modifying the mod; fix errors listed in issues.csv")
    official = read_json(project.root / "vanilla/languages.json")["data"]["languages"][locale]
    resolved = {variant: fonts.resolve(project, variant, entry, official)
                for variant, entry in config["fonts"].items()}
    target = project.root / "dist" / locale
    target.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".build-", dir=target.parent))
    output = stage / locale
    output.mkdir()
    package = output
    languages = []
    try:
        if data["final"] == data["official"]:
            shutil.copyfile(project.root / "vanilla/languages" / locale / f"{locale}.csv", package / f"{locale}.csv")
        else:
            write_csv(package / f"{locale}.csv", GAME_FIELDS, data["final"])
        (package / "fonts").mkdir()
        scripts, sources = [], []
        for variant, font in resolved.items():
            font_file = "fonts/" + variant + font["path"].suffix.lower()
            shutil.copyfile(font["path"], package / font_file)
            if font["licenses"] is not None:
                shutil.copytree(font["licenses"], package / "licenses" / variant)
            sources.append(f"[{variant}]\nFont: {font['name']}\nSource: {font['url'] or 'Official game font'}\n")
            language_name = official["display_name"] + " · " + ("Sans" if variant == "sans" else "Pixel")
            language_id = mod_language_id(locale, variant)
            scripts.append(format_script(language_id, language_name, locale, font_file, official))
            languages.append({"variant": variant, "name": language_name, "font": font["name"]})
        (package / "FONT.txt").write_text("\n".join(sources), encoding="utf-8")
        (package / "init.script").write_text("\n".join(scripts), encoding="utf-8")
        tags = ["language", "translation", "font"]
        if "sans" in resolved:
            tags.extend(["sans", "sans-serif", "non-pixel"])
        (package / "meta.ini").write_text(
            f'[mod]\nname={config["name"]}\ndescription=Translation for {official["display_name"]}\n'
            f'version=v0.1.0\nauthor=dec32\ntags={",".join(tags)}\n[leave blank]\n', encoding="utf-8")
        (package / "icon.png").write_bytes(icon())
    except Exception:
        shutil.rmtree(stage)
        raise
    publish([(output, target)], stage)
    return {"data": data, "target": target,
            "packages": [{"target": target, "name": config["name"], "languages": languages}]}


def install(project):
    locale, game = project.locale, project.game
    if game is None:
        raise ValueError("Set GAME_DIR in .env to install the mod")
    load_config(project)
    target = game / "Mods" / mod_id(locale)
    if target.exists() and not (target / ".zsbt-managed").is_file():
        raise ValueError(f"Refusing to overwrite an unowned folder: {target}")
    result = build(project)
    mods = game / "Mods"
    mods.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".zsbt-install-", dir=mods))
    try:
        source = stage / target.name
        shutil.copytree(result["packages"][0]["target"], source)
        (source / ".zsbt-managed").write_text("Managed by zero-sievert-better-translation\n", encoding="utf-8")
    except Exception:
        shutil.rmtree(stage)
        raise
    replacements = [(source, target)]
    legacy_sans = mods / (mod_id(locale) + "_sans")
    if legacy_sans.exists():
        if (legacy_sans / ".zsbt-managed").is_file():
            replacements.append((None, legacy_sans))
            print(f"Consolidating previous managed Sans mod into {target}")
        else:
            print(f"Retained unowned legacy Sans folder: {legacy_sans}; disable it to avoid duplicate language entries")
    publish(replacements, stage)
    return {**result, "installed": [target]}
