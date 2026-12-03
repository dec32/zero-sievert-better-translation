"""Translation tasks, fix/fill editing, and inspection commands."""
from collections import Counter
import json
import os
from pathlib import Path
import tempfile

from localization import (
    TRANSLATION_FIELDS, inspect_translation, load_translation,
    read_csv, reject_legacy_patch, save_report, translation_inputs, write_csv,
)


def progress(project):
    """Surface update work without changing source files."""
    from upstream import load_lock
    from review import load_review
    lock = load_lock(project.root)
    print(f"Upstream Steam build: {lock['steam_build_id'] if lock else 'unlocked; run just sync'}")
    data = load_translation(project)
    if data["reclassified"]:
        print(f"{len(data['reclassified'])} overrides changed fix/fill classification; run just sync to save current classification")
    if data["obsolete"]:
        print(f"{len(data['obsolete'])} removed overrides excluded from output; retained for inspection: "
              + ", ".join(row["Descriptor"] for row in data["obsolete"][:5]))
    if data["source_available"]:
        try:
            reviewed = load_review(project)
        except (OSError, ValueError, KeyError) as error:
            print(f"Review progress unavailable: {error}. Inspect review.csv or run just review-status for details.")
            return data
        counts = Counter(task["State"] for task in reviewed["tasks"])
        print(f"Review: stale={counts['stale']}, pending={counts['pending']}, deferred={counts['deferred']}; "
              "use just review (stale first)")
        removed = set(reviewed["records"]) - {row["Descriptor"] for row in data["official"]}
        if removed:
            print(f"{len(removed)} removed review records retained")
    return data


def status(project):
    locale, game = project.locale, project.game
    folder = project.root / "patch" / locale
    reject_legacy_patch(folder)
    print(f"TARGET_LANG={locale}\nGAME_DIR={game}")
    official = project.root / "vanilla/languages" / locale / f"{locale}.csv"
    if official.is_file() and (folder / "fix.csv").exists() and (folder / "fill.csv").exists():
        data = load_translation(project)
        print(f"{locale}: {len(data['official'])} entries, {len(data['fixes'])} fixes, {len(data['fills'])} fills, {len(data['pending'])} missing translations")
        if data["source_available"]:
            eligible = sum(bool(data["sources"].get(row["Descriptor"], {}).get("Text", "").strip()) for row in data["pending"])
            print(f"{eligible} missing translations have English source; use just groups to choose a batch")
        else:
            print("English source CSV is absent; import it before running just next")
    else:
        print("Not initialized; run just sync")


def check(project):
    data = inspect_translation(project)
    report = save_report(project, data)
    if report["errors"]:
        raise ValueError("Fix blocking issues before building or installing; see work/<lang>/issues.csv")
    return data


def next_tasks(project, limit=20, prefix="", descriptors=()):
    locale = project.locale
    if limit < 1 or limit > 200:
        raise ValueError("Use a limit between 1 and 200")
    data = load_translation(project, require_source=True)
    requested = set(descriptors)
    unknown = requested - {row["Descriptor"] for row in data["official"]}
    if unknown:
        raise ValueError("Unknown Descriptor: " + ", ".join(sorted(unknown)))
    candidates = [row for row in data["pending"] if row["Descriptor"].startswith(prefix)
                  and (not requested or row["Descriptor"] in requested)
                  and data["sources"].get(row["Descriptor"], {}).get("Text", "").strip()]
    overrides = {row["Descriptor"]: row["Text"] for row in data["work"]}
    final = {row["Descriptor"]: row for row in data["rendered"]}
    tasks = []
    for row in candidates[:limit]:
        key = row["Descriptor"]
        source_row = data["sources"][key]
        tasks.append({"Descriptor": key, "Source": source_row["Text"],
                      "Official": row["Text"], "Override": overrides.get(key), "Current": final[key]["Text"],
                      "Context": row["Context"], "CharLimit": row["CharLimit"],
                      "SourceContext": source_row.get("Context", "")})
    output = project.root / "work" / locale / "next.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({"locale": locale, "tasks": tasks}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Selected {len(tasks)} of {len(candidates)} missing translations: {output}")
    for task in tasks[:5]:
        print(f"{task['Descriptor']} ({task['Context']})")
    return tasks


def task_groups(project, depth=3, prefix=""):
    locale = project.locale
    if not 1 <= depth <= 20:
        raise ValueError("Use a depth between 1 and 20")
    data = load_translation(project, require_source=True)
    groups = Counter(".".join(row["Descriptor"].split(".")[:depth]) for row in data["pending"]
                     if row["Descriptor"].startswith(prefix)
                     and data["sources"].get(row["Descriptor"], {}).get("Text", "").strip())
    for group, count in sorted(groups.items()):
        print(f"{group}: {count}")
    print(f"{sum(groups.values())} missing translations in {len(groups)} groups (depth={depth})")
    return dict(sorted(groups.items()))


def apply_translations(project, input_path):
    """Validate a batch and route entries to fix/fill by official text, in official order."""
    incoming = read_csv(input_path, TRANSLATION_FIELDS)
    data = load_translation(project)
    folder, official = data["folder"], data["official"]
    merged = {row["Descriptor"]: row for row in data["work"]}
    known = {row["Descriptor"] for row in official}
    unknown = {row["Descriptor"] for row in incoming} - known
    if unknown:
        raise ValueError("Unknown Descriptor: " + ", ".join(sorted(unknown)))
    merged.update((row["Descriptor"], row) for row in incoming)
    rows = [merged[row["Descriptor"]] for row in official if row["Descriptor"] in merged]
    checked = inspect_translation(project, override_rows=rows)
    errors = [item for item in checked["issues"] if item["Severity"] == "error"]
    if errors:
        raise ValueError("Translations unchanged; " + "; ".join(f"{i['Descriptor']}: {i['Message']}" for i in errors))
    fixes, fills = translation_inputs(checked)
    # Stage all changed files and their original bytes before replacing either one.
    # Roll back completed replacements on an I/O error; process crashes are not transactional.
    staged, backups, replaced = {}, {}, []
    try:
        for name, previous, updated in (("fix.csv", data["stored_fixes"], fixes), ("fill.csv", data["stored_fills"], fills)):
            if previous == updated:
                continue
            path = folder / name
            with tempfile.NamedTemporaryFile(dir=folder, prefix=".translation-", suffix=".csv", delete=False) as handle:
                temporary = Path(handle.name)
            staged[path] = temporary
            write_csv(temporary, TRANSLATION_FIELDS, updated)
            with tempfile.NamedTemporaryFile(dir=folder, prefix=".translation-", suffix=".bak", delete=False) as handle:
                backups[path] = Path(handle.name)
                handle.write(path.read_bytes())
        for path, temporary in staged.items():
            os.replace(temporary, path)
            replaced.append(path)
    except OSError as error:
        failed = []
        for path in reversed(replaced):
            try:
                os.replace(backups[path], path)
            except OSError:
                failed.append(f"{path} (original saved in {backups.pop(path)})")
        if failed:
            raise OSError("Could not restore translation inputs: " + "; ".join(failed)) from error
        raise
    finally:
        for temporary in (*staged.values(), *backups.values()):
            temporary.unlink(missing_ok=True)
    print(f"Applied {len(incoming)} entries; {len(fixes)} fixes in {folder / 'fix.csv'}, {len(fills)} fills in {folder / 'fill.csv'}")
    for item in checked["issues"]:
        print(f"WARNING {item['Descriptor']} [{item['Code']}]: {item['Message']}")
    return rows
