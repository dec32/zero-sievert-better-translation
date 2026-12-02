"""Translation tasks, fix/fill editing, and inspection commands."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

from localization import (
    GAME_FIELDS, TRANSLATION_FIELDS, REGEX_FIELDS, inspect_translation, load_regex,
    load_translation, read_csv, read_json, regex_result, reject_legacy_patch,
    save_report, split_translations, write_csv,
)


def init(project):
    locale, game = project.locale, project.game
    target = project.root / "vanilla/languages"
    if not target.exists():
        if game is None:
            raise ValueError("Import vanilla files or set GAME_DIR in .env")
        source = game / "ZS_vanilla/languages"
        if not source.is_dir():
            raise ValueError(f"Game language directory missing: {source}")
        # Verify original CSVs before importing; keep exact source bytes.
        for path in source.glob("*/*.csv"):
            read_csv(path, GAME_FIELDS)
        shutil.copytree(source, target)
        shutil.copyfile(game / "ZS_vanilla/gamedata/languages.json", project.root / "vanilla/languages.json")
        manifest = game.parent.parent / "appmanifest_1782120.acf"
        match = re.search(r'"buildid"\s+"(\d+)"', manifest.read_text(encoding="utf-8")) if manifest.exists() else None
        provenance = {"source": str(game), "steam_build": match[1] if match else None, "files": {p.relative_to(project.root / "vanilla").as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((project.root / "vanilla").rglob("*")) if p.is_file()}}
        (project.root / "vanilla/manifest.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    original = target / locale / f"{locale}.csv"
    base = read_csv(original, GAME_FIELDS)
    folder = project.root / "translation" / locale
    reject_legacy_patch(folder)
    for name in ("fix.csv", "fill.csv"):
        path = folder / name
        if path.exists():
            print(f"Preserved existing translation input: {path}")
        else:
            write_csv(path, TRANSLATION_FIELDS, [])
            print(f"Initialized {path}: empty translations for {len(base)} official entries")
    regex = folder / "regex.csv"
    if not regex.exists():
        write_csv(regex, REGEX_FIELDS, [])
    print("Translation inputs ready; run just next to export missing translations")


def status(project):
    locale, game = project.locale, project.game
    folder = project.root / "translation" / locale
    reject_legacy_patch(folder)
    print(f"TARGET_LANG={locale}\nGAME_DIR={game}")
    if (folder / "fix.csv").exists() and (folder / "fill.csv").exists():
        data = load_translation(project)
        print(f"{locale}: {len(data['official'])} entries, {len(data['fixes'])} fixes, {len(data['fills'])} fills, {len(data['pending'])} missing translations")
        if data["source_available"]:
            eligible = sum(bool(data["sources"].get(row["Descriptor"], {}).get("Text", "").strip()) for row in data["pending"])
            print(f"{eligible} missing translations have English source; use just groups to choose a batch")
        else:
            print("English source CSV is absent; import it before running just next")
    else:
        print("Not initialized; run just init")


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
        tasks.append({"Descriptor": key, "Source": data["sources"][key]["Text"],
                      "Official": row["Text"], "Override": overrides.get(key), "Current": final[key]["Text"],
                      "Context": row["Context"], "CharLimit": row["CharLimit"]})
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


def regex_preview(project, prefix=""):
    locale = project.locale
    data = load_translation(project)
    rules = load_regex(data["folder"] / "regex.csv")
    rows = [row for row in data["rendered"] if row["Descriptor"].startswith(prefix)]
    _, changes = regex_result(rows, rules)
    output = project.root / "work" / locale / "regex-changes.csv"
    write_csv(output, ["Rule", "Pattern", "Descriptor", "Before", "After", "Matches"], changes)
    for index, (pattern, replacement) in enumerate(rules, start=1):
        affected = [change for change in changes if change["Rule"] == index]
        print(f"Regex #{index} {pattern.pattern!r} -> {replacement!r}: {len(affected)} entries / {sum(c['Matches'] for c in affected)} matches")
        for change in affected:
            print(f"  {change['Descriptor']}")
            print(f"    Before: {json.dumps(change['Before'], ensure_ascii=False)}")
            print(f"    After:  {json.dumps(change['After'], ensure_ascii=False)}")
    print(f"{len({c['Descriptor'] for c in changes})} entries affected; full details: {output}")
    return changes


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
    fixes, fills = split_translations(rows, official)
    # Stage all changed files and their original bytes before replacing either one.
    # Roll back completed replacements on an I/O error; process crashes are not transactional.
    staged, backups, replaced = {}, {}, []
    try:
        for name, previous, updated in (("fix.csv", data["fixes"], fixes), ("fill.csv", data["fills"], fills)):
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
