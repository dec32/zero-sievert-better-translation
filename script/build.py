"""Build and install translation mods using the original game font and layout."""
import configparser
from dataclasses import replace
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

from localization import GAME_FIELDS, inspect_translation, load_languages, write_csv


def mod_id():
    return "BetterTrans"


def render_icon(source, target):
    """Render the source SVG into the staged mod without system font dependencies."""
    try:
        import resvg_py
    except ImportError as error:
        raise ValueError("SVG icon rendering requires resvg-py; run python -m pip install -r requirements.txt") from error
    try:
        png = resvg_py.svg_to_bytes(svg_path=str(source), width=1024, height=1024, skip_system_fonts=True)
    except (OSError, ValueError, RuntimeError) as error:
        raise ValueError(f"Cannot render icon from {source}: {error}") from error
    target.write_bytes(png)


def format_script(language_id, language_name, locale, official):
    offsets = ",\n".join(
        f"\t{{x : {item['x']}, y : {item['y']}, linebreak_height : {item['linebreak_height']}}}"
        for item in official["font_offset"]
    )
    lid = json.dumps(language_id)
    name = json.dumps(language_name, ensure_ascii=False)
    csv_file = json.dumps(f"{locale}.csv")
    # A package-local font works in both Mods/ and Steam's Workshop cache.
    font = json.dumps("silver.ttf")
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


def write_gun_names(output, locale, final_rows, guns):
    """Restore exactly the packaged base text, including any fixes and spacing."""
    names = {gun["descriptor"]: gun["text"] for gun in guns}
    original = [{"Descriptor": row["Descriptor"], "Text": row["Text"]}
                for row in final_rows if row["Descriptor"] in names]
    real = [{**row, "Text": names[row["Descriptor"]]} for row in original]
    if locale == "chinese_simplified":
        real = format_chinese_rows(real)
    for filename, rows in (("guns.csv", real), ("guns_original.csv", original)):
        write_csv(output / locale / filename, ["Descriptor", "Text"], rows)


def gun_script(locales):
    template = Path(__file__).with_name("guns.script").read_text(encoding="utf-8")
    calls = [f'if LanguageAddStrings({json.dumps(locale)}, {json.dumps(locale + "/")} + _file) <= 0 {{ return false }}'
             for locale in locales]
    return template.replace("-- LOAD_NAMES", "\n        ".join(calls))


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
    metadata_path = project.root / "metadata/meta.ini"
    metadata_bytes = metadata_path.read_bytes()
    metadata = configparser.ConfigParser(interpolation=None)
    try:
        metadata.read_string(metadata_bytes.decode("utf-8-sig"))
    except configparser.Error as error:
        raise ValueError(f"{metadata_path}: invalid game metadata: {error}") from error
    for key in ("name", "description", "version", "author"):
        if not metadata.get("mod", key, fallback="").strip().strip('"'):
            raise ValueError(f"{metadata_path}: missing or empty [mod] {key}")
    metadata_name = metadata["mod"]["name"].strip().strip('"')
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
        errors = [i for i in data["issues"] if i["Severity"] == "error"]
        if errors:
            raise ValueError(f"{locale}: build stopped before modifying the mod; "
                             + "; ".join(f"{i['Descriptor']}: {i['Message']}" for i in errors))
        translations.append(data)
    target = project.root / "dist" / "better-trans"
    archive = target.with_suffix(".zip")
    target.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".build-", dir=target.parent))
    release = stage / target.name
    output = release / "mods" / mod_id()
    output.mkdir(parents=True)
    languages, scripts, gun_locales = [], [], []
    try:
        for data in translations:
            locale = data["locale"]
            official = official_languages[locale]
            final_rows = format_chinese_rows(data["final"]) if locale == "chinese_simplified" else data["final"]
            if final_rows == data["official"]:
                shutil.copyfile(project.root / "vanilla/languages" / locale / f"{locale}.csv", output / f"{locale}.csv")
            else:
                write_csv(output / f"{locale}.csv", GAME_FIELDS, final_rows)
            if data["guns"]:
                write_gun_names(output, locale, final_rows, data["guns"])
                gun_locales.append(locale)
            language_name = official["display_name"]
            scripts.append(format_script(locale, language_name, locale, official))
            languages.append({"name": language_name, "locale": locale})
        if gun_locales:
            scripts.append(gun_script(gun_locales))
        (output / "init.script").write_text("\n".join(scripts), encoding="utf-8")
        (output / "meta.ini").write_bytes(metadata_bytes)
        render_icon(project.root / "asset/icon.svg", output / "icon.png")
        shutil.copyfile(project.root / "vanilla/languages/english/silver.ttf", output / "silver.ttf")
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
            "packages": [{"target": target / "mods" / mod_id(), "name": metadata_name, "languages": languages}]}


def preserve_workshop_metadata(previous, replacement):
    """Carry game-written Workshop identity into an installation, never the release."""
    if not previous.exists():
        return
    old = configparser.ConfigParser(interpolation=None)
    new = configparser.ConfigParser(interpolation=None)
    try:
        old.read(previous, encoding="utf-8-sig")
        if not old.has_section("leave blank") or not old.items("leave blank"):
            return
        new.read(replacement, encoding="utf-8-sig")
    except configparser.Error as error:
        raise ValueError(f"Cannot preserve Workshop metadata from {previous}: {error}") from error
    new["leave blank"] = dict(old.items("leave blank"))
    with replacement.open("w", encoding="utf-8") as handle:
        new.write(handle)


def installation_targets(project):
    """Resolve both runtime locations before replacing or removing mod files."""
    if project.game is None:
        raise ValueError("Set GAME_DIR in .env to install or uninstall the mod")
    game = project.game.resolve()
    if not game.is_dir():
        raise ValueError(f"GAME_DIR must be an existing game directory: {game}")
    targets = [game / "mods" / mod_id(), game / "vm" / "mods" / mod_id()]
    resolved = []
    for target in targets:
        destination = target.resolve()
        if destination == game or not destination.is_relative_to(game):
            raise ValueError(f"Mod installation path escapes GAME_DIR: {target}")
        if target.is_symlink() or getattr(os.path, "isjunction", lambda _: False)(target):
            raise ValueError(f"Mod installation path must not be a link: {target}")
        if target.exists() and not target.is_dir():
            raise ValueError(f"Mod installation path is not a directory: {target}")
        resolved.append(destination)
    if len(set(resolved)) != len(targets):
        raise ValueError("The two mod installation paths resolve to the same directory")
    return game, targets


def install(project):
    game, targets = installation_targets(project)
    result = build(project)
    stage = Path(tempfile.mkdtemp(prefix=".zsbt-install-", dir=game))
    replacements = []
    try:
        for index, target in enumerate(targets):
            target.parent.mkdir(parents=True, exist_ok=True)
            source = stage / f"mod-{index}"
            shutil.copytree(result["packages"][0]["target"], source)
            preserve_workshop_metadata(target / "meta.ini", source / "meta.ini")
            replacements.append((source, target))
    except Exception:
        shutil.rmtree(stage)
        raise
    publish(replacements, stage)
    return {**result, "installed": targets}


def uninstall(project):
    """Remove both local installations together without building a package."""
    game, targets = installation_targets(project)
    installed = [target for target in targets if target.exists()]
    if installed:
        stage = Path(tempfile.mkdtemp(prefix=".zsbt-uninstall-", dir=game))
        publish([(None, target) for target in installed], stage)
    return {"uninstalled": installed}
