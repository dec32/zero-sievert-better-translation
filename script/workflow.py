"""Generate complete editable worksheets and save explicitly confirmed clean patches."""
from dataclasses import replace
import os
from pathlib import Path
import tempfile

from localization import (
    TRANSLATION_FIELDS, WORK_FIELDS, csv_bytes, inspect_translation,
    is_gun_name, load_translation, read_csv,
)

REFERENCES = {
    "chinese_simplified": "chinese_traditional", "chinese_traditional": "chinese_simplified",
    "spanish_es": "spanish_latam", "spanish_latam": "spanish_es",
}


def work_path(project):
    return project.root / "work" / project.locale / "work.csv"


def replace_files(updates):
    """Stage file writes and backups before replacing; retain failed recovery files."""
    staged, backups, replaced = {}, {}, []
    try:
        for path, content in updates.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".worksheet-", delete=False) as handle:
                staged[path] = Path(handle.name)
                handle.write(content)
            if path.exists():
                with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".worksheet-backup-", delete=False) as handle:
                    backups[path] = Path(handle.name)
                    handle.write(path.read_bytes())
        for path, temporary in staged.items():
            os.replace(temporary, path)
            replaced.append(path)
    except OSError as error:
        failed = []
        for path in reversed(replaced):
            try:
                if path in backups:
                    os.replace(backups[path], path)
                else:
                    path.unlink(missing_ok=True)
            except OSError:
                failed.append(f"{path} (backup: {backups.pop(path, None)})")
        if failed:
            raise OSError("Could not restore files: " + "; ".join(failed)) from error
        raise
    finally:
        for temporary in (*staged.values(), *backups.values()):
            temporary.unlink(missing_ok=True)


def context(row, source):
    parts = [row["Context"]] if row["Context"] else []
    if source.get("Context") and source["Context"] != row["Context"]:
        parts.append("English context: " + source["Context"])
    if row["CharLimit"] and row["CharLimit"].lower() != "none":
        parts.append("Character hint: " + row["CharLimit"])
    if source.get("CharLimit") and source["CharLimit"] != row["CharLimit"]:
        parts.append("English character hint: " + source["CharLimit"])
    return "\n".join(parts)


def reference_texts(project):
    locale = REFERENCES.get(project.locale)
    if locale is None:
        return {}
    path = project.root / "vanilla" / "languages" / locale / f"{locale}.csv"
    if not path.exists():
        return {}
    return load_translation(replace(project, locale=locale))["editable"]


def generate_work(project, refresh=False):
    data = load_translation(project, require_source=True)
    sheet = work_path(project)
    previous = []
    if sheet.exists():
        if not refresh:
            # Never overwrite edits or rebase them onto a new official version implicitly.
            print(f"Using existing worksheet: {sheet}; edit it directly. "
                  f"Use just work {project.locale} --refresh to regenerate from saved patches.")
            return sheet
        # Opinions with no patch are local worksheet content and survive regeneration.
        previous = read_csv(sheet, WORK_FIELDS)
    opinions = {r["descriptor"]: r["note"] for r in previous}
    references = reference_texts(project)
    patched = data["editable"]
    notes = {row["descriptor"]: row["note"] for row in data["input_fixes"] + data["input_fills"]}
    notes.update({r["descriptor"]: r["note"] for r in data["guns"]})
    rows = []
    for row in data["official"]:
        key = row["Descriptor"]
        source = data["sources"].get(key, {})
        rows.append({"descriptor": key, "source": source.get("Text", ""), "vanilla": row["Text"],
                     "reference": references.get(key, ""), "patched": patched[key],
                     "context": context(row, source), "note": opinions.get(key, notes.get(key, ""))})
    replace_files({sheet: csv_bytes(WORK_FIELDS, rows)})
    print(f"Generated {len(rows)} entries: {sheet}")
    return sheet


def load_work(project):
    sheet = work_path(project)
    if not sheet.exists():
        raise ValueError(f"Generate the worksheet first: just work {project.locale}")
    rows = read_csv(sheet, WORK_FIELDS)
    data = load_translation(project, require_source=True)
    expected = {r["Descriptor"] for r in data["official"]}
    actual = {r["descriptor"] for r in rows}
    if actual != expected:
        raise ValueError(f"Worksheet must contain every descriptor exactly once; missing={len(expected - actual)}, "
                         f"unknown={len(actual - expected)}. Restore filtered/deleted rows before saving.")
    by_key = {r["Descriptor"]: r for r in data["official"]}
    for row in rows:
        original = by_key[row["descriptor"]]
        source = data["sources"].get(row["descriptor"], {})
        if (row["source"] != source.get("Text", "") or row["vanilla"] != original["Text"]
                or row["context"] != context(original, source)):
            raise ValueError(f"{row['descriptor']}: source, vanilla or context differs from current official data. "
                             "Edit patched and note; after an upstream update, preserve your edits before --refresh.")
    return rows, data


def proposed_patches(rows, data):
    by_key = {r["descriptor"]: r for r in rows}
    base = {r["descriptor"]: r for r in data["fixes"] + data["fills"]}
    stale = {r["descriptor"]: r["text"] for r in data["stale"]}
    fixes, fills, guns = [], [], []
    for original in data["official"]:
        key = original["Descriptor"]
        row = by_key[key]
        result = {"descriptor": key, "text": row["patched"], "note": row["note"]}
        if is_gun_name(key, data["sources"].get(key, original)["Context"]):
            # A pre-existing correction or missing translation must remain
            # available when the player turns real names off.
            saved = base.get(key)
            if saved and saved["text"] != row["vanilla"]:
                (fixes if original["Text"].strip() else fills).append(saved)
            if row["patched"] == row["vanilla"] or row["patched"] == stale.get(key):
                continue
            if saved and row["patched"] == saved["text"]:
                continue
            (guns if original["Text"].strip() or saved else fills).append(result)
        elif row["patched"] != row["vanilla"]:
            (fixes if original["Text"].strip() else fills).append(result)
    return fixes, fills, guns


def check(project):
    rows, data = load_work(project)
    return inspect_translation(project, patch_inputs=proposed_patches(rows, data))


def save_patch(project):
    rows, data = load_work(project)
    fixes, fills, guns = proposed_patches(rows, data)
    checked = inspect_translation(project, patch_inputs=(fixes, fills, guns))
    errors = [i for i in checked["issues"] if i["Severity"] == "error"]
    if errors:
        raise ValueError("Patches unchanged; " + "; ".join(f"{i['Descriptor']}: {i['Message']}" for i in errors))
    # The complete worksheet is the explicit confirmation, including stale fills.
    updates = {data["folder"] / "fix.csv": csv_bytes(TRANSLATION_FIELDS, fixes),
               data["folder"] / "fill.csv": csv_bytes(TRANSLATION_FIELDS, fills)}
    gun_path = data["folder"] / "guns.csv"
    if guns or gun_path.exists():
        updates[gun_path] = csv_bytes(TRANSLATION_FIELDS, guns)
    replace_files(updates)
    print(f"Saved clean patches for {project.locale}: fixed={len(fixes)}, filled={len(fills)}, guns={len(guns)}")
    return checked


def progress(project):
    from upstream import load_lock
    lock = load_lock(project.root)
    print(f"Upstream Steam build: {lock['steam_build_id'] if lock else 'unlocked; run just sync'}")
    data = load_translation(project)
    print(f"{project.locale}: {len(data['official'])} entries, fixed={len(data['fixes'])}, "
          f"filled={len(data['fills'])}, stale={len(data['stale'])}, missing={len(data['pending'])}, guns={len(data['guns'])}")
    if data["stale"]:
        print("Stale fills retained; compare vanilla and patched in the worksheet before just patch.")
    if data["obsolete"]:
        print(f"{len(data['obsolete'])} removed descriptors retained until the complete worksheet is saved")
    return data


def status(project):
    patch_root, work_root = project.root / "patch", project.root / "work"
    locales = {p.name for p in patch_root.iterdir() if p.is_dir()} if patch_root.exists() else set()
    if work_root.exists():
        locales.update(p.name for p in work_root.iterdir() if (p / "work.csv").exists())
    for locale in sorted(locales or {project.locale}):
        language_project = replace(project, locale=locale)
        official = project.root / "vanilla/languages" / locale / f"{locale}.csv"
        if not official.exists():
            print(f"{locale}: official data unavailable; run just sync")
            continue
        progress(language_project)
        sheet = work_path(language_project)
        if not sheet.exists():
            print(f"  No worksheet; just work {locale}")
            continue
        try:
            rows, _ = load_work(language_project)
            print(f"  Worksheet: {len(rows)} rows, {sheet}")
        except (ValueError, OSError, KeyError) as error:
            print(f"  Worksheet needs attention: {error}")
