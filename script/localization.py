"""Shared translation data, rendering, validation, and report storage."""
from collections import Counter
import csv
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Optional
import re

GAME_FIELDS = ["Number", "Descriptor", "Context", "CharLimit", "Text"]
TRANSLATION_FIELDS = ["Descriptor", "Text"]
PLACEHOLDERS = re.compile(r"\[[A-Z][A-Z0-9_]*\]|%(?:\d+\$)?[-+#0]*\d*(?:\.\d+)?[sdif]|</?[A-Za-z_][A-Za-z0-9_]*(?:=[^<>]*)?>")



@dataclass(frozen=True)
class Project:
    """Explicit paths and language selection shared by workflow and build commands."""

    root: Path
    locale: str = "chinese_simplified"
    game: Optional[Path] = None
    name: str = "ZSBT"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_languages(config_path, language_dir):
    """Resolve shipped languages and the mod's Chinese menu display names."""
    languages = read_json(config_path)["data"]["languages"]
    locale = "chinese_traditional"
    if locale not in languages and (language_dir / locale / f"{locale}.csv").is_file():
        languages[locale] = {
            **languages["chinese_simplified"],
            "csv": f"ZS_vanilla/languages/{locale}/{locale}.csv",
            "font": f"ZS_vanilla/languages/{locale}/silver.ttf",
        }
    for locale, name in (("chinese_simplified", "中文（简体）"),
                         ("chinese_traditional", "中文（繁体）")):
        if locale in languages:
            languages[locale] = {**languages[locale], "display_name": name}
    return languages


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


def render_rows(work, vanilla):
    official_keys = {row["Descriptor"] for row in vanilla}
    overrides = {}
    for row in work:
        descriptor = row["Descriptor"]
        if descriptor not in official_keys:
            raise ValueError(f"{descriptor}: override has no matching official entry")
        overrides[descriptor] = row["Text"]
    output = []
    for row in vanilla:
        descriptor = row["Descriptor"]
        output.append({**row, "Text": overrides.get(descriptor, row["Text"])})
    return output


def split_translations(rows, official):
    """Classify literal translations against official text, rejecting unknown/duplicate keys."""
    originals = {row["Descriptor"]: row for row in official}
    fixes, fills, seen = [], [], set()
    for row in rows:
        key = row["Descriptor"]
        if key not in originals:
            raise ValueError(f"Unknown Descriptor: {key}")
        if key in seen:
            raise ValueError(f"{key}: duplicate translation across fix.csv and fill.csv")
        seen.add(key)
        (fixes if originals[key]["Text"].strip() else fills).append(row)
    return fixes, fills


def reject_legacy_patch(folder):
    if (folder / "patch.csv").exists():
        raise ValueError(f"{folder / 'patch.csv'}: legacy input; split it into fix.csv and fill.csv according to whether official Text is nonempty")


def load_translation(project, require_source=False, override_rows=None):
    """Load literal translation inputs without running quality checks."""
    locale = project.locale
    folder = project.root / "patch" / locale
    reject_legacy_patch(folder)
    official = read_csv(project.root / "vanilla/languages" / locale / f"{locale}.csv", GAME_FIELDS)
    stored_fixes = read_csv(folder / "fix.csv", TRANSLATION_FIELDS)
    stored_fills = read_csv(folder / "fill.csv", TRANSLATION_FIELDS)
    stored = stored_fixes + stored_fills if override_rows is None else override_rows
    known = {row["Descriptor"] for row in official}
    seen = set()
    for row in stored:
        if row["Descriptor"] in seen:
            raise ValueError(f"{row['Descriptor']}: duplicate translation across fix.csv and fill.csv")
        seen.add(row["Descriptor"])
    obsolete = [row for row in stored if row["Descriptor"] not in known]
    fixes, fills = split_translations([row for row in stored if row["Descriptor"] in known], official)
    original_fix_keys = {row["Descriptor"] for row in stored_fixes}
    reclassified = [row["Descriptor"] for row in fixes if row["Descriptor"] not in original_fix_keys]
    reclassified += [row["Descriptor"] for row in fills if row["Descriptor"] in original_fix_keys]
    work = fixes + fills
    source_path = project.root / "vanilla/languages/english/english.csv"
    english = read_csv(source_path, GAME_FIELDS) if require_source or source_path.exists() else []
    rendered = render_rows(work, official)
    translated = {row["Descriptor"]: row["Text"] for row in rendered}
    pending = [row for row in official if not row["Text"].strip()
               and not translated[row["Descriptor"]].strip()]
    return {"locale": locale, "folder": folder, "work": work, "fixes": fixes, "fills": fills, "official": official,
            "stored_fixes": stored_fixes, "stored_fills": stored_fills,
            "obsolete": obsolete, "reclassified": reclassified,
            "sources": {row["Descriptor"]: row for row in english}, "rendered": rendered, "final": rendered,
            "pending": pending, "source_available": source_path.exists()}


def translation_inputs(data):
    """Order active entries by vanilla; retain removed entries in their existing file."""
    active = {row["Descriptor"]: row for row in data["work"]}
    fixes, fills = split_translations(
        [active[row["Descriptor"]] for row in data["official"] if row["Descriptor"] in active],
        data["official"],
    )
    known = {row["Descriptor"] for row in data["official"]}
    fixes += [row for row in data["stored_fixes"] if row["Descriptor"] not in known]
    fills += [row for row in data["stored_fills"] if row["Descriptor"] not in known]
    return fixes, fills


def text_features(text):
    return {
        "placeholders": Counter(PLACEHOLDERS.findall(text)),
        "numbers": Counter(re.findall(r"[+-]?\d+(?:[.,]\d+)?%?", PLACEHOLDERS.sub("", text))),
        "linebreaks": (text.count("\\n"), text.count("\n")),
    }


def inspect_translation(project, override_rows=None):
    locale = project.locale
    data = load_translation(project, override_rows=override_rows)
    originals = {row["Descriptor"]: row for row in data["official"]}
    sources = data["sources"]
    issues = []

    def compare(row, reference, baseline=None):
        key, text = row["Descriptor"], row["Text"]
        actual = text_features(text)
        expected = text_features(reference) if reference is not None else None
        inherited = text_features(baseline) if baseline is not None else None

        def issue(severity, code, message):
            issues.append({"Severity": severity, "Descriptor": key, "Code": code,
                           "Message": message})

        if reference and reference.strip() and not text.strip() and (baseline is None or baseline.strip()):
            issue("warning", "empty", "Text is empty")
        for code in ("placeholders", "numbers", "linebreaks"):
            if expected is None or actual[code] == expected[code] or (inherited is not None and actual[code] == inherited[code]):
                continue
            issue("error" if code == "placeholders" else "warning", code,
                  f"Expected {expected[code]}, found {actual[code]}")
        if reference is not None and locale != "english" and text.strip() == reference.strip() and re.search(r"[A-Za-z]{3}", reference):
            issue("warning", "same_as_english", "Text is identical to English")
        limit = row["CharLimit"]
        previous = baseline if baseline is not None else (reference or "")
        new_translation = baseline is None
        if limit.isdigit() and 0 < int(limit) < len(text) and (new_translation or len(text) > len(previous)):
            issue("warning", "length", f"{len(text)} characters exceed the hint {limit}")

    for row in data["rendered"]:
        key = row["Descriptor"]
        original = originals[key]["Text"]
        if row["Text"] == original:
            continue
        source = sources.get(key)
        compare(row, source["Text"] if source is not None else None,
                baseline=original if original.strip() else None)
    return {**data, "issues": issues}


def save_report(project, data):
    """Write validation artifacts without printing command output."""
    folder = project.root / "work" / data["locale"]
    folder.mkdir(parents=True, exist_ok=True)
    write_csv(folder / "issues.csv", ["Severity", "Descriptor", "Code", "Message"], data["issues"])
    report = {"locale": data["locale"], "entries": len(data["final"]), "overrides": len(data["work"]),
              "fixes": len(data["fixes"]), "fills": len(data["fills"]),
              "obsolete_overrides": [row["Descriptor"] for row in data["obsolete"]],
              "reclassified": data["reclassified"],
              "missing_translations": len(data["pending"]), "source_comparisons": data["source_available"],
              "errors": sum(i["Severity"] == "error" for i in data["issues"]),
              "warnings": sum(i["Severity"] == "warning" for i in data["issues"]),
              "issue_counts": dict(Counter(i["Code"] for i in data["issues"]))}
    (folder / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report
