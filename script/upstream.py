"""Synchronize official inputs and their Steam build, preserving translation work."""
from dataclasses import replace
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

from localization import (
    GAME_FIELDS, TRANSLATION_FIELDS, load_translation, read_csv, read_json,
    reject_legacy_patch, translation_inputs, write_csv,
)

APP_ID = "1782120"


def load_lock(root):
    path = root / "upstream.lock"
    if not path.exists():
        return None
    data = read_json(path)
    if (not isinstance(data, dict) or set(data) != {"steam_app_id", "steam_build_id"} or data["steam_app_id"] != APP_ID
            or not isinstance(data["steam_build_id"], str)
            or not re.fullmatch(r"[1-9][0-9]*", data["steam_build_id"])):
        raise ValueError(f"{path}: invalid upstream lock")
    return data


def source_build(game, supplied=None):
    """Steam installs expose appmanifest; standalone depot downloads need an explicit ID."""
    detected = None
    if game is not None:
        for folder in (game, *game.parents):
            manifest = folder / f"appmanifest_{APP_ID}.acf"
            if manifest.exists():
                text = manifest.read_text(encoding="utf-8-sig")
                app = re.search(r'"appid"\s+"(\d+)"', text)
                build = re.search(r'"buildid"\s+"(\d+)"', text)
                if not app or app[1] != APP_ID or not build:
                    raise ValueError(f"Cannot identify ZERO Sievert build in {manifest}")
                detected = build[1]
                break
    if supplied is not None and not re.fullmatch(r"[1-9][0-9]*", supplied):
        raise ValueError("--build-id must be a positive Steam Build ID")
    if supplied and detected and supplied != detected:
        raise ValueError(f"--build-id {supplied} disagrees with Steam manifest build {detected}")
    build = detected or supplied
    if not build or not re.fullmatch(r"[1-9][0-9]*", build):
        raise ValueError("Cannot determine Steam Build ID. For a standalone depot, supply its verified --build-id.")
    return build


def validate_vanilla(folder, locale):
    config = read_json(folder / "languages.json")["data"]["languages"]
    if "english" not in config or locale not in config:
        raise ValueError(f"Official language configuration must include english and {locale}")
    for language, settings in config.items():
        language_folder = folder / "languages" / language
        read_csv(language_folder / f"{language}.csv", GAME_FIELDS)
        font = language_folder / Path(settings["font"]).name
        if not font.is_file():
            raise ValueError(f"Official font missing: {font}")


def same_inputs(left, right):
    def files(folder):
        return {p.relative_to(folder) for p in folder.rglob("*")
                if p.is_file() and (p.relative_to(folder).parts[0] == "languages" or p.name == "languages.json")}
    paths = files(left)
    return paths == files(right) and all((left / p).read_bytes() == (right / p).read_bytes() for p in paths)


class RecoveryError(OSError):
    """Keep transaction backups if rollback itself fails."""


def replace_paths(replacements, backup_folder):
    completed = []
    try:
        for index, (source, target) in enumerate(replacements):
            backup = backup_folder / str(index)
            existed = target.exists()
            if existed:
                os.replace(target, backup)
            completed.append((target, backup, existed))
            os.replace(source, target)
    except OSError as error:
        failures = []
        for target, backup, existed in reversed(completed):
            try:
                if target.is_dir():
                    shutil.rmtree(target)
                else:
                    target.unlink(missing_ok=True)
                if existed:
                    os.replace(backup, target)
            except OSError:
                failures.append(str(target))
        if failures:
            raise RecoveryError(f"Sync rollback failed for {', '.join(failures)}; backups retained in {backup_folder}") from error
        raise


def sync(project, build_id=None):
    """Stage and validate before adopting a newer build; equal builds are idempotent."""
    lock = load_lock(project.root)
    game = project.game
    build = source_build(game, build_id) if game is not None or build_id is not None else (
        lock["steam_build_id"] if lock else None)
    if build is None:
        raise ValueError("Set GAME_DIR or supply a verified --build-id for existing vanilla inputs")
    if lock and int(build) < int(lock["steam_build_id"]):
        raise ValueError(f"Refusing downgrade from build {lock['steam_build_id']} to {build}")
    if lock and int(build) > int(lock["steam_build_id"]) and game is None:
        raise ValueError("Set GAME_DIR to the newer game/depot directory; cannot relabel existing vanilla as a newer build")
    target = project.root / "vanilla"
    stage = Path(tempfile.mkdtemp(prefix=".sync-", dir=project.root))
    keep_backups = False
    try:
        staged_vanilla = stage / "vanilla"
        staged_vanilla.mkdir()
        if game is not None:
            shutil.copytree(game / "ZS_vanilla/languages", staged_vanilla / "languages")
            shutil.copyfile(game / "ZS_vanilla/gamedata/languages.json", staged_vanilla / "languages.json")
        else:
            shutil.copytree(target / "languages", staged_vanilla / "languages")
            shutil.copyfile(target / "languages.json", staged_vanilla / "languages.json")
        validate_vanilla(staged_vanilla, project.locale)
        if lock and build == lock["steam_build_id"] and (target / "languages").exists():
            if not same_inputs(staged_vanilla, target):
                raise ValueError(f"Build {build} has different official content; check the source version before syncing")
        translations = project.root / "translation"
        if translations.exists():
            shutil.copytree(translations, stage / "translation")
        locales = {p.name for p in (stage / "translation").iterdir() if p.is_dir()} if (stage / "translation").exists() else set()
        locales.add(project.locale)
        plans = []
        from review import REVIEW_FIELDS, order_records, validate_record
        for locale in sorted(locales):
            folder = stage / "translation" / locale
            reject_legacy_patch(folder)
            if not (staged_vanilla / "languages" / locale / f"{locale}.csv").exists():
                print(f"{locale}: language removed upstream; retained translation files, skipped reconciliation")
                continue
            for name in ("fix.csv", "fill.csv"):
                if not (folder / name).exists():
                    write_csv(folder / name, TRANSLATION_FIELDS, [])
            data = load_translation(replace(project, root=stage, locale=locale))
            fixes, fills = translation_inputs(data)
            write_csv(folder / "fix.csv", TRANSLATION_FIELDS, fixes)
            write_csv(folder / "fill.csv", TRANSLATION_FIELDS, fills)
            names = ["fix.csv", "fill.csv"]
            if (folder / "review.csv").exists():
                records = read_csv(folder / "review.csv", REVIEW_FIELDS)
                for record in records:
                    validate_record(record)
                write_csv(folder / "review.csv", REVIEW_FIELDS, order_records(records, data["official"]))
                names.append("review.csv")
            plans.append((locale, names, len(data["reclassified"]), len(data["obsolete"])))
        new_lock = {"steam_app_id": APP_ID, "steam_build_id": build}
        (stage / "upstream.lock").write_text(json.dumps(new_lock, indent=2) + "\n", encoding="utf-8")
        replacements = [(staged_vanilla, target)]
        for locale, names, _, _ in plans:
            destination = translations / locale
            destination.mkdir(parents=True, exist_ok=True)
            for name in names:
                source, output = stage / "translation" / locale / name, destination / name
                if not output.exists() or source.read_bytes() != output.read_bytes():
                    replacements.append((source, output))
        replacements.append((stage / "upstream.lock", project.root / "upstream.lock"))
        backups = stage / "backups"
        backups.mkdir()
        replace_paths(replacements, backups)
        print(f"Upstream Steam build: {lock['steam_build_id'] if lock else 'unlocked'} -> {build}")
        for locale, _, moved, obsolete in plans:
            print(f"{locale}: {moved} fix/fill entries reclassified; {obsolete} removed overrides retained, excluded from output")
    except RecoveryError:
        keep_backups = True
        raise
    finally:
        if not keep_backups:
            shutil.rmtree(stage)
    from workflow import progress
    for locale, _, _, _ in plans:
        progress(replace(project, locale=locale))
    print("Continue with just groups / just next for missing text and just review for stale or new entries. Commit upstream.lock with translation/review changes.")
