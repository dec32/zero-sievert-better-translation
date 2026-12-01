"""Local translation workflow. Python 3.12+, no third-party dependencies."""
import argparse
from collections import Counter
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import sys
import zlib

ROOT = Path(__file__).resolve().parents[1]
GAME_FIELDS = ["Number", "Descriptor", "Context", "CharLimit", "Text"]
GLOSSARY_FIELDS = ["Key", "Text"]
REGEX_FIELDS = ["Pattern", "Replacement"]
PROGRESS_FIELDS = ["Descriptor", "Status", "TextHash", "Note"]
STATUSES = ("todo", "draft", "needs_changes", "reviewed", "verified")
PLACEHOLDERS = re.compile(r"\[[A-Z][A-Z0-9_]*\]|%(?:\d+\$)?[-+#0]*\d*(?:\.\d+)?[sdif]|</?[A-Za-z_][A-Za-z0-9_]*(?:=[^<>]*)?>")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def settings():
    env = {}
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                key, value = line.split("=", 1)
                env[key.strip()] = value.strip().strip('"').strip("'")
    locale = os.environ.get("TARGET_LANG", env.get("TARGET_LANG", "chinese_simplified"))
    if not re.fullmatch(r"[A-Za-z0-9_-]+", locale):
        raise ValueError("Invalid TARGET_LANG")
    game_dir = os.environ.get("GAME_DIR", env.get("GAME_DIR"))
    if not game_dir:
        raise ValueError("Set GAME_DIR in .env (see .env.example)")
    game = Path(game_dir).expanduser()
    config = ROOT / "vanilla/languages.json"
    if not config.exists():
        config = game / "ZS_vanilla/gamedata/languages.json"
    languages = read_json(config)["data"]["languages"]
    if locale not in languages:
        raise ValueError(f"Unknown TARGET_LANG {locale}; choose an official language ID from {config}")
    name = languages[locale]["display_name"] + " · Better Translation"
    return locale, {"name": name}, game


def read_csv(path, fields, key_field="Descriptor"):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != fields:
            raise ValueError(f"Unexpected columns in {path}; expected {fields}")
        result = list(reader)
    seen = set()
    for line, row in enumerate(result, start=2):
        key = row[key_field]
        if not key or key in seen or None in row or any(v is None for v in row.values()):
            raise ValueError(f"{path}:{line}: malformed row or duplicate {key_field}: {key}")
        seen.add(key)
    return result


def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def expand_text(text, resolve):
    """Expand references once; doubled braces produce literal braces."""
    output = []
    index = 0
    while index < len(text):
        if text.startswith("{{", index):
            output.append("{")
            index += 2
        elif text.startswith("}}", index):
            output.append("}")
            index += 2
        elif text[index] == "{":
            end = text.find("}", index + 1)
            if end == -1:
                raise ValueError("Unclosed reference; use {{ for a literal opening brace")
            key = text[index + 1:end]
            if not re.fullmatch(r"[^\W\d][\w.-]*", key):
                raise ValueError(f"Invalid glossary reference: {{{key}}}")
            output.append(resolve(key))
            index = end + 1
        elif text[index] == "}":
            raise ValueError("Unmatched closing brace; use }} for a literal closing brace")
        else:
            output.append(text[index])
            index += 1
    return "".join(output)


def load_glossary(path):
    entries = read_csv(path, GLOSSARY_FIELDS, key_field="Key")
    raw = {}
    for row in entries:
        key = row["Key"]
        if not re.fullmatch(r"[^\W\d][\w.-]*", key):
            raise ValueError(f"Invalid glossary key: {key}")
        if not row["Text"]:
            raise ValueError(f"Empty glossary definition: {key}")
        raw[key] = row["Text"]
    resolved = {}

    def resolve(key, chain=()):
        if key in resolved:
            return resolved[key]
        if key in chain:
            raise ValueError("Circular glossary reference: " + " -> ".join((*chain, key)))
        if key not in raw:
            raise ValueError("Unknown glossary key: " + " -> ".join((*chain, key)))
        if len(chain) >= 100:
            raise ValueError("Glossary nesting exceeds 100 references: " + key)
        resolved[key] = expand_text(raw[key], lambda nested: resolve(nested, (*chain, key)))
        return resolved[key]

    for key in raw:
        resolve(key)
    return resolved


def render_rows(work, vanilla, glossary):
    official_keys = {row["Descriptor"] for row in vanilla}
    overrides = {}
    for row in work:
        descriptor = row["Descriptor"]
        if descriptor not in official_keys:
            raise ValueError(f"{descriptor}: override has no matching official entry")
        def resolve(key):
            if key not in glossary:
                raise ValueError(f"Unknown glossary key: {key}")
            return glossary[key]
        try:
            overrides[descriptor] = expand_text(row["Text"], resolve)
        except ValueError as error:
            raise ValueError(f"{descriptor}: {error}") from error
    output = []
    for row in vanilla:
        descriptor = row["Descriptor"]
        output.append({**row, "Text": overrides.get(descriptor, row["Text"])})
    return output


def load_regex(path):
    rules = []
    for line, row in enumerate(read_csv(path, REGEX_FIELDS, key_field="Pattern"), start=2):
        try:
            pattern = re.compile(row["Pattern"])
            pattern.sub(row["Replacement"], "")
        except (re.error, IndexError) as error:
            raise ValueError(f"{path}:{line}: invalid regex rule: {error}") from error
        rules.append((pattern, row["Replacement"]))
    return rules


def apply_regex(rows, rules):
    return regex_result(rows, rules)[0]


def regex_result(rows, rules):
    result = []
    changes = []
    for row in rows:
        text = row["Text"]
        for index, (pattern, replacement) in enumerate(rules, start=1):
            before = text
            text, matches = pattern.subn(replacement, text)
            if matches:
                changes.append({"Rule": index, "Pattern": pattern.pattern, "Descriptor": row.get("Descriptor", ""), "Before": before, "After": text, "Matches": matches})
        result.append({**row, "Text": text})
    return result, changes


def text_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_progress(path):
    if not path.exists():
        return {}
    rows = read_csv(path, PROGRESS_FIELDS)
    for row in rows:
        if row["Status"] not in STATUSES:
            raise ValueError(f"{path}: {row['Descriptor']}: invalid Status {row['Status']}; use {', '.join(STATUSES)}")
        if row["TextHash"] and not re.fullmatch(r"[a-f0-9]{64}", row["TextHash"]):
            raise ValueError(f"{path}: {row['Descriptor']}: invalid TextHash; use mark to record a review")
    return {row["Descriptor"]: row for row in rows}


def review_state(row, progress, official, source, locale):
    status = progress["Status"] if progress else ("todo" if not official.strip() and source.strip() else "draft")
    seed = locale != "english" and bool(source.strip()) and not official.strip() and row["Text"].strip() == source.strip()
    stale = bool(progress and status in {"reviewed", "verified"} and progress["TextHash"] != text_hash(row["Text"]))
    if stale:
        status = "needs_changes"
    if seed or (not row["Text"].strip() and source.strip()):
        status = "todo"
    return status, stale, seed


def inspect_translation(locale):
    folder = ROOT / "translation" / locale
    work = read_csv(folder / f"{locale}.csv", GAME_FIELDS)
    official = read_csv(ROOT / "vanilla/languages" / locale / f"{locale}.csv", GAME_FIELDS)
    english = read_csv(ROOT / "vanilla/languages/english/english.csv", GAME_FIELDS)
    glossary = load_glossary(folder / "glossary.csv")
    rules = load_regex(folder / "regex.csv")
    final, changes = regex_result(render_rows(work, official, glossary), rules)
    originals = {row["Descriptor"]: row for row in official}
    sources = {row["Descriptor"]: row for row in english}
    progress = load_progress(folder / "progress.csv")
    issues, states = [], {}

    def issue(severity, key, code, message):
        issues.append({"Severity": severity, "Descriptor": key, "Code": code, "Message": message})

    for key in progress.keys() - originals.keys():
        raise ValueError(f"progress.csv: unknown Descriptor: {key}")
    for row in final:
        key, text = row["Descriptor"], row["Text"]
        source = sources.get(key, {}).get("Text", "")
        original = originals[key]["Text"]
        current = progress.get(key)
        state, stale, seed = review_state(row, current, original, source, locale)
        states[key] = state
        if current is None:
            issue("warning", key, "progress_missing", "Run just init to create the progress entry")
        if stale:
            issue("warning", key, "review_stale", "Final text changed after review; review again and run mark")
        if seed:
            issue("warning", key, "untranslated", "English seed text still needs translation")
        if source.strip() and not text.strip():
            issue("warning", key, "empty", "Final translation is empty; confirm the intended result")
        if key in sources:
            expected = Counter(PLACEHOLDERS.findall(source))
            actual = Counter(PLACEHOLDERS.findall(text))
            if expected != actual:
                severity = "error" if text != original else "warning"
                issue(severity, key, "placeholders", f"Expected {dict(expected)}, found {dict(actual)}; preserve game variables and tags")
            numbers = lambda value: Counter(re.findall(r"[+-]?\d+(?:[.,]\d+)?%?", PLACEHOLDERS.sub("", value)))
            if numbers(source) != numbers(text):
                issue("warning", key, "numbers", "Numbers/signs/percentages differ from English; verify the game meaning")
            if source.count("\\n") != text.count("\\n") or source.count("\n") != text.count("\n"):
                issue("warning", key, "linebreaks", "Line breaks differ from English; check the intended layout")
            if locale != "english" and text.strip() == source.strip() and re.search(r"[A-Za-z]{3}", source) and not seed:
                issue("warning", key, "same_as_english", "Confirm this is an intentional name or untranslated text")
        limit = row["CharLimit"]
        if limit.isdigit() and int(limit) > 0 and len(text) > int(limit):
            issue("warning", key, "length", f"{len(text)} characters exceed the hint {limit}; check in game")
    return {"locale": locale, "folder": folder, "work": work, "official": official, "sources": sources,
            "final": final, "glossary": glossary, "progress": progress, "states": states,
            "issues": issues, "regex_changes": changes, "rules": rules}


def sync_progress(data):
    original = {row["Descriptor"]: row["Text"] for row in data["official"]}
    rows = []
    for row in data["final"]:
        key = row["Descriptor"]
        current = data["progress"].get(key)
        if current:
            rows.append({**current, "Status": data["states"][key]})
        else:
            source = data["sources"].get(key, {}).get("Text", "")
            state = "todo" if not original[key].strip() and source.strip() else "draft"
            rows.append({"Descriptor": key, "Status": state, "TextHash": "", "Note": ""})
    write_csv(data["folder"] / "progress.csv", PROGRESS_FIELDS, rows)


def save_report(data):
    folder = ROOT / "work" / data["locale"]
    folder.mkdir(parents=True, exist_ok=True)
    write_csv(folder / "issues.csv", ["Severity", "Descriptor", "Code", "Message"], data["issues"])
    write_csv(folder / "regex-changes.csv", ["Rule", "Pattern", "Descriptor", "Before", "After", "Matches"], data["regex_changes"])
    report = {"locale": data["locale"], "entries": len(data["final"]), "overrides": len(data["work"]),
              "states": dict(Counter(data["states"].values())),
              "errors": sum(i["Severity"] == "error" for i in data["issues"]),
              "warnings": sum(i["Severity"] == "warning" for i in data["issues"]),
              "issue_counts": dict(Counter(i["Code"] for i in data["issues"])),
              "regex": [{"rule": index, "pattern": pattern.pattern,
                         "entries": sum(c["Rule"] == index for c in data["regex_changes"]),
                         "matches": sum(c["Matches"] for c in data["regex_changes"] if c["Rule"] == index)}
                        for index, (pattern, _) in enumerate(data["rules"], start=1)]}
    (folder / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{data['locale']}: {report['entries']} entries, {report['overrides']} overrides; " + ", ".join(f"{s}={report['states'].get(s, 0)}" for s in STATUSES))
    print(f"Checks: {report['errors']} errors, {report['warnings']} warnings. Reports: {folder}")
    for rule in report["regex"]:
        print(f"Regex #{rule['rule']} {rule['pattern']}: {rule['entries']} entries / {rule['matches']} matches")
    for item in sorted(data["issues"], key=lambda i: i["Severity"] != "error")[:5]:
        print(f"{item['Severity'].upper()} {item['Descriptor']} [{item['Code']}]: {item['Message']}")
    print("Next: just next; inspect work/<lang>/issues.csv and regex-changes.csv; review final text before marking it.")
    return report


def pending_rows(vanilla, english):
    source = {row["Descriptor"]: row["Text"] for row in english}
    return [{**row, "Text": source[row["Descriptor"]]} for row in vanilla
            if not row["Text"].strip() and source.get(row["Descriptor"], "").strip()]


def init(locale, language, game):
    source = game / "ZS_vanilla/languages"
    if not source.is_dir():
        raise ValueError(f"Game language directory missing: {source}")
    # Verify original CSVs before importing; keep exact source bytes.
    for path in source.glob("*/*.csv"):
        read_csv(path, GAME_FIELDS)
    target = ROOT / "vanilla/languages"
    if not target.exists():
        shutil.copytree(source, target)
        shutil.copyfile(game / "ZS_vanilla/gamedata/languages.json", ROOT / "vanilla/languages.json")
        manifest = game.parent.parent / "appmanifest_1782120.acf"
        match = re.search(r'"buildid"\s+"(\d+)"', manifest.read_text(encoding="utf-8")) if manifest.exists() else None
        provenance = {"source": str(game), "steam_build": match[1] if match else None, "files": {p.relative_to(ROOT / "vanilla").as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((ROOT / "vanilla").rglob("*")) if p.is_file()}}
        (ROOT / "vanilla/manifest.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    original = target / locale / f"{locale}.csv"
    base = read_csv(original, GAME_FIELDS)
    work = ROOT / "translation" / locale / f"{locale}.csv"
    if work.exists():
        print(f"Preserved existing translation: {work}")
    else:
        work.parent.mkdir(parents=True, exist_ok=True)
        english = read_csv(target / "english/english.csv", GAME_FIELDS)
        pending = pending_rows(base, english)
        write_csv(work, GAME_FIELDS, pending)
        print(f"Initialized {locale}: {len(pending)} pending translations for {len(base)} official entries")
    # Agents write this document in the target language.
    progress = work.parent / "progress.md"
    if not progress.exists():
        progress.write_text("", encoding="utf-8")
    glossary = work.parent / "glossary.csv"
    if not glossary.exists():
        write_csv(glossary, GLOSSARY_FIELDS, [])
    regex = work.parent / "regex.csv"
    if not regex.exists():
        write_csv(regex, REGEX_FIELDS, [])
    sync_progress(inspect_translation(locale))
    print(f"Progress initialized/preserved: {work.parent / 'progress.csv'}; run just next")


def icon():
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    pixels = b"".join(b"\0" + b"".join(bytes((50, 180, 140)) if 12 <= x < 52 and 12 <= y < 52 else bytes((22, 30, 38)) for x in range(64)) for y in range(64))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b"")


def build(locale, language, game):
    data = inspect_translation(locale)
    report = save_report(data)
    if report["errors"]:
        raise ValueError("Build stopped before modifying the mod; fix errors listed in issues.csv")
    work, vanilla, rendered = data["work"], data["official"], data["final"]
    font_config = read_json(ROOT / "vanilla/languages.json")["data"]["languages"][locale]
    font = ROOT / "vanilla/languages" / locale / Path(font_config["font"]).name
    if not font.is_file():
        raise ValueError(f"Font missing: {font}")
    target = ROOT / "dist" / locale
    target.mkdir(parents=True, exist_ok=True)
    if rendered == vanilla:
        shutil.copyfile(ROOT / "vanilla/languages" / locale / f"{locale}.csv", target / f"{locale}.csv")
    else:
        write_csv(target / f"{locale}.csv", GAME_FIELDS, rendered)
    font_name = "font" + font.suffix
    shutil.copyfile(font, target / font_name)
    lid = json.dumps("zsbt_" + locale.replace("-", "_"))
    offsets = ",".join("{x:%s,y:%s,linebreak_height:%s}" % (o["x"], o["y"], o["linebreak_height"]) for o in font_config["font_offset"])
    script = f'LanguageCreate({lid},{json.dumps(language["name"], ensure_ascii=False)},"{locale}.csv","{font_name}")\n'
    script += f'LanguageSetFontSizes({lid},{json.dumps(font_config["font_sizes"])})\n'
    script += f'LanguageSetFontOffsets({lid},[{offsets}])\n'
    (target / "init.script").write_text(script, encoding="utf-8")
    (target / "meta.ini").write_text(f'[mod]\nname=ZSBT_{locale}\ndescription=Better translation for {locale}\nversion=v0.1.0\nauthor=zero-sievert-better-translation contributors\ntags=language,translation\n[leave blank]\n', encoding="utf-8")
    (target / "icon.png").write_bytes(icon())
    print(f"Built {len(rendered)} entries with {len(work)} overrides: {target}")


def install(locale, language, game):
    source = ROOT / "dist" / locale
    target = game / "Mods" / f"ZSBT_{locale}"
    if target.exists() and not (target / ".zsbt-managed").exists():
        raise ValueError(f"Refusing to overwrite an unowned folder: {target}")
    build(locale, language, game)
    target.mkdir(parents=True, exist_ok=True)
    for path in source.iterdir():
        if path.is_file():
            shutil.copyfile(path, target / path.name)
    (target / ".zsbt-managed").write_text("Managed by zero-sievert-better-translation\n", encoding="utf-8")
    print(f"Installed: {target}\nEnable the mod and choose {language['name']} in the game's language settings.")


def status(locale, language, game):
    path = ROOT / "translation" / locale / f"{locale}.csv"
    print(f"TARGET_LANG={locale}\nGAME_DIR={game}")
    if path.exists():
        save_report(inspect_translation(locale))
    else:
        print("Not initialized; run just init")


def check(locale, language, game):
    report = save_report(inspect_translation(locale))
    if report["errors"]:
        raise ValueError("Fix blocking issues before building or installing")


def next_tasks(locale, limit=20, prefix=""):
    data = inspect_translation(locale)
    save_report(data)
    if limit < 1 or limit > 200:
        raise ValueError("Use a limit between 1 and 200")
    priority = {"todo": 0, "needs_changes": 1, "draft": 2, "reviewed": 3, "verified": 4}
    candidates = [row for row in data["final"] if row["Descriptor"].startswith(prefix) and data["states"][row["Descriptor"]] not in {"reviewed", "verified"}]
    errors = {item["Descriptor"] for item in data["issues"] if item["Severity"] == "error"}
    candidates.sort(key=lambda row: (row["Descriptor"] not in errors, priority[data["states"][row["Descriptor"]]]))
    official = {row["Descriptor"]: row for row in data["official"]}
    overrides = {row["Descriptor"]: row["Text"] for row in data["work"]}
    tasks = []
    for row in candidates[:limit]:
        key = row["Descriptor"]
        tasks.append({"Descriptor": key, "Status": data["states"][key], "Source": data["sources"].get(key, {}).get("Text", ""),
                      "Official": official[key]["Text"], "Override": overrides.get(key), "Current": row["Text"], "Context": row["Context"], "CharLimit": row["CharLimit"],
                      "Note": data["progress"].get(key, {}).get("Note", ""), "Issues": [i for i in data["issues"] if i["Descriptor"] == key],
                      "RegexChanges": [change for change in data["regex_changes"] if change["Descriptor"] == key]})
    output = ROOT / "work" / locale / "next.json"
    output.write_text(json.dumps({"locale": locale, "tasks": tasks, "glossary": data["glossary"]}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Selected {len(tasks)} of {len(candidates)} pending entries: {output}")
    for task in tasks[:5]:
        print(f"{task['Status']}: {task['Descriptor']} ({task['Context']})")
    return tasks


def mark(locale, descriptor, new_status, note=None):
    data = inspect_translation(locale)
    final = {row["Descriptor"]: row for row in data["final"]}
    if descriptor not in final:
        raise ValueError(f"Unknown Descriptor: {descriptor}")
    if new_status not in STATUSES:
        raise ValueError(f"Unknown status: {new_status}")
    current = data["progress"].get(descriptor, {"Descriptor": descriptor, "Status": "draft", "TextHash": "", "Note": ""})
    message = current["Note"] if note is None else note
    if new_status in {"reviewed", "verified"}:
        blocking = [i for i in data["issues"] if i["Descriptor"] == descriptor and (i["Severity"] == "error" or i["Code"] in {"untranslated", "placeholders"})]
        if blocking:
            raise ValueError(f"{descriptor}: resolve {', '.join(i['Code'] for i in blocking)} before marking reviewed")
    if new_status == "verified" and (data["states"][descriptor] not in {"reviewed", "verified"} or not message.strip()):
        raise ValueError("Mark reviewed first and record in-game verification evidence in Note")
    sync_progress(data)
    progress_path = data["folder"] / "progress.csv"
    rows = read_csv(progress_path, PROGRESS_FIELDS)
    for row in rows:
        if row["Descriptor"] == descriptor:
            row.update(Status=new_status, TextHash=text_hash(final[descriptor]["Text"]) if new_status in {"reviewed", "verified"} else "", Note=message)
    write_csv(progress_path, PROGRESS_FIELDS, rows)
    print(f"{descriptor}: {new_status}. Progress: {progress_path}")
    warnings = sorted({i["Code"] for i in data["issues"] if i["Descriptor"] == descriptor and i["Severity"] == "warning" and i["Code"] not in {"progress_missing", "review_stale"}})
    if warnings:
        print("Review findings: " + ", ".join(warnings) + "; record decisions in progress.csv Note")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init", "build", "install", "status", "check", "next", "mark"])
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--prefix", default="")
    parser.add_argument("--descriptor")
    parser.add_argument("--status", choices=STATUSES)
    parser.add_argument("--note")
    args = parser.parse_args()
    try:
        locale, language, game = settings()
        if args.command == "next":
            next_tasks(locale, args.limit, args.prefix)
        elif args.command == "mark":
            if not args.descriptor or not args.status:
                raise ValueError("mark requires --descriptor and --status")
            mark(locale, args.descriptor, args.status, args.note)
        else:
            globals()[args.command](locale, language, game)
    except (OSError, ValueError, KeyError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
