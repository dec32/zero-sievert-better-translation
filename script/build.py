"""Build and install translation mods using the original game font and layout."""
from dataclasses import replace
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile
import zlib
from zipfile import ZIP_DEFLATED, ZipFile

from localization import GAME_FIELDS, inspect_translation, read_json, save_report, write_csv


def icon():
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    pixels = b"".join(b"\0" + b"".join(bytes((50, 180, 140)) if 12 <= x < 52 and 12 <= y < 52 else bytes((22, 30, 38)) for x in range(64)) for y in range(64))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b"")


def mod_id():
    return "BetterTrans"


def mod_language_id(locale):
    return f"{locale}_modded".lower().replace("-", "_")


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
                    if target.is_dir():
                        shutil.rmtree(target)
                    else:
                        target.unlink()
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
    official_languages = read_json(project.root / "vanilla/languages.json")["data"]["languages"]
    locales = sorted(folder.name for folder in (project.root / "patch").iterdir()
                     if folder.is_dir() and ((folder / "fix.csv").exists() or (folder / "fill.csv").exists()))
    if not locales:
        raise ValueError("No maintained language sources found under patch/<lang>/")
    translations = []
    resources = {}
    for locale in locales:
        if locale not in official_languages:
            raise ValueError(f"{locale}: maintained language is unavailable upstream; cannot include it in the Workshop mod")
        language_project = replace(project, locale=locale)
        data = inspect_translation(language_project)
        report = save_report(language_project, data)
        if report["errors"]:
            raise ValueError(f"{locale}: build stopped before modifying the mod; fix errors listed in work/{locale}/issues.csv")
        translations.append(data)
        official = official_languages[locale]
        font = project.root / "vanilla/languages" / locale / Path(official["font"]).name
        if not font.is_file():
            raise ValueError(f"Official font missing: {font}")
        resources[locale] = font
    target = project.root / "dist" / "better-trans"
    archive = target.with_suffix(".zip")
    target.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".build-", dir=target.parent))
    release = stage / target.name
    output = release / "mods" / mod_id()
    output.mkdir(parents=True)
    languages, scripts = [], []
    try:
        for data in translations:
            locale = data["locale"]
            official = official_languages[locale]
            if data["final"] == data["official"]:
                shutil.copyfile(project.root / "vanilla/languages" / locale / f"{locale}.csv", output / f"{locale}.csv")
            else:
                write_csv(output / f"{locale}.csv", GAME_FIELDS, data["final"])
            font = resources[locale]
            font_name = font.name
            if (output / font_name).exists() and (output / font_name).read_bytes() != font.read_bytes():
                font_name = locale + "_" + font.name
            if not (output / font_name).exists():
                shutil.copyfile(font, output / font_name)
            language_name = official["display_name"] + " · Better Trans"
            scripts.append(format_script(mod_language_id(locale), language_name, locale, font_name, official))
            languages.append({"name": language_name, "locale": locale})
        (output / "init.script").write_text("\n".join(scripts), encoding="utf-8")
        (output / "meta.ini").write_text(
            '[mod]\nname=Better Trans\ndescription=Translation corrections and missing translations\n'
            'version=v0.1.0\nauthor=dec32\ntags=language,translation\n[leave blank]\n', encoding="utf-8")
        (output / "icon.png").write_bytes(icon())
        shutil.copyfile(project.root / "INSTALL.md", release / "INSTALL.md")
        staged_archive = stage / archive.name
        with ZipFile(staged_archive, "w", compression=ZIP_DEFLATED) as package:
            for source in sorted(release.rglob("*")):
                if source.is_file():
                    package.write(source, source.relative_to(release).as_posix())
    except Exception:
        shutil.rmtree(stage)
        raise
    publish([(release, target), (staged_archive, archive)], stage)
    return {"data": translations[0], "translations": translations, "target": target,
            "archive": archive,
            "packages": [{"target": target / "mods" / mod_id(), "name": "Better Trans", "languages": languages}]}


def install(project):
    game = project.game
    if game is None:
        raise ValueError("Set GAME_DIR in .env to install the mod")
    target = game / "mods" / mod_id()
    if target.exists() and not (target / ".zsbt-managed").is_file():
        raise ValueError(f"Refusing to overwrite an unowned folder: {target}")
    result = build(project)
    mods = game / "mods"
    mods.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".zsbt-install-", dir=mods))
    try:
        source = stage / target.name
        shutil.copytree(result["packages"][0]["target"], source)
        (source / ".zsbt-managed").write_text("Managed by zero-sievert-better-translation\n", encoding="utf-8")
    except Exception:
        shutil.rmtree(stage)
        raise
    publish([(source, target)], stage)
    return {**result, "installed": [target]}
