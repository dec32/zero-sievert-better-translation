"""Build and install translation mods using the original game font and layout."""
from dataclasses import replace
import json
import os
from pathlib import Path
import re
import shutil
import struct
import tempfile
import zlib
from zipfile import ZIP_DEFLATED, ZipFile

from localization import GAME_FIELDS, inspect_translation, load_languages, save_report, write_csv


def icon():
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    pixels = b"".join(b"\0" + b"".join(bytes((50, 180, 140)) if 12 <= x < 52 and 12 <= y < 52 else bytes((22, 30, 38)) for x in range(64)) for y in range(64))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b"")


def mod_id():
    return "BetterTrans"


def format_script(language_id, language_name, locale, official):
    offsets = ",\n".join(
        f"\t{{x : {item['x']}, y : {item['y']}, linebreak_height : {item['linebreak_height']}}}"
        for item in official["font_offset"]
    )
    lid = json.dumps(language_id)
    name = json.dumps(language_name, ensure_ascii=False)
    csv_file = json.dumps(f"{locale}.csv")
    # LanguageCreate prefixes every font argument with the mod directory.
    font = json.dumps("../../ZS_vanilla/languages/english/silver.ttf")
    return (
        f"LanguageCreate({lid}, {name}, {csv_file}, {font})\n"
        f"LanguageSetFontSizes({lid}, {json.dumps(official['font_sizes'])})\n"
        f"LanguageSetFontOffsets({lid}, [\n{offsets}\n])\n"
    )


# Han, Kana, and Hangul letters; punctuation is intentionally excluded.
_CJK = r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af\U00020000-\U000323af]"
_WESTERN_WORD = r"[A-Za-z0-9]"


def format_chinese_text(text):
    """Add half-width spaces at CJK/Western word boundaries in generated output."""
    text = re.sub(f"({_CJK})(?={_WESTERN_WORD})", r"\1 ", text)
    return re.sub(f"(?<={_WESTERN_WORD})({_CJK})", r" \1", text)


def format_chinese_rows(rows):
    return [{**row, "Text": format_chinese_text(row["Text"])} for row in rows]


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


def build(project, version="v0.1.0"):
    official_languages = load_languages(project.root / "vanilla/languages.json", project.root / "vanilla/languages")
    locales = sorted(folder.name for folder in (project.root / "patch").iterdir()
                     if folder.is_dir() and ((folder / "fix.csv").exists() or (folder / "fill.csv").exists()))
    if not locales:
        raise ValueError("No maintained language sources found under patch/<lang>/")
    translations = []
    for locale in locales:
        if locale not in official_languages:
            raise ValueError(f"{locale}: maintained language is unavailable upstream; cannot include it in the Workshop mod")
        language_project = replace(project, locale=locale)
        data = inspect_translation(language_project)
        report = save_report(language_project, data)
        if report["errors"]:
            raise ValueError(f"{locale}: build stopped before modifying the mod; fix errors listed in work/{locale}/issues.csv")
        translations.append(data)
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
            final_rows = format_chinese_rows(data["final"]) if locale == "chinese_simplified" else data["final"]
            if final_rows == data["official"]:
                shutil.copyfile(project.root / "vanilla/languages" / locale / f"{locale}.csv", output / f"{locale}.csv")
            else:
                write_csv(output / f"{locale}.csv", GAME_FIELDS, final_rows)
            language_name = official["display_name"]
            scripts.append(format_script(locale, language_name, locale, official))
            languages.append({"name": language_name, "locale": locale})
        (output / "init.script").write_text("\n".join(scripts), encoding="utf-8")
        (output / "meta.ini").write_text(
            '[mod]\nname=Better Trans | 更好的翻译 | 更好的翻譯 | より良い翻訳 | 더 나은 번역\n'
            'description=Corrects translations and fills missing text for Simplified Chinese, Traditional Chinese, Japanese and Korean. '
            '| 修正并补全简体中文、繁体中文、日语和韩语翻译。 '
            '| 修正並補全簡體中文、繁體中文、日語和韓語翻譯。 '
            '| 簡体字中国語・繁体字中国語・日本語・韓国語の誤訳を修正し、未翻訳のテキストを補完します。 '
            '| 중국어 간체·번체, 일본어, 한국어의 오역을 수정하고 누락된 번역을 보완합니다.\n'
            'version=' + version + '\nauthor=dec32\ntags=language,translation\n[leave blank]\n', encoding="utf-8")
        (output / "icon.png").write_bytes(icon())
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
    result = build(project)
    mods = game / "mods"
    mods.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".zsbt-install-", dir=mods))
    try:
        source = stage / target.name
        shutil.copytree(result["packages"][0]["target"], source)
    except Exception:
        shutil.rmtree(stage)
        raise
    publish([(source, target)], stage)
    return {**result, "installed": [target]}
