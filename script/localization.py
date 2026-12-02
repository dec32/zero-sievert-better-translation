"""Shared translation data, rendering, validation, and report storage."""
from collections import Counter
import csv
from dataclasses import dataclass
import json
from pathlib import Path
import re

GAME_FIELDS = ["Number", "Descriptor", "Context", "CharLimit", "Text"]
TRANSLATION_FIELDS = ["Descriptor", "Text"]
REGEX_FIELDS = ["Pattern", "Replacement"]
PLACEHOLDERS = re.compile(r"\[[A-Z][A-Z0-9_]*\]|%(?:\d+\$)?[-+#0]*\d*(?:\.\d+)?[sdif]|</?[A-Za-z_][A-Za-z0-9_]*(?:=[^<>]*)?>")



@dataclass(frozen=True)
class Project:
    """Explicit paths and language selection shared by workflow and build commands."""

    root: Path
    locale: str = "chinese_simplified"
    game: Path | None = None
    name: str = "Better Translation"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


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


def regex_result(rows, rules):
    result = []
    changes = []
    for row in rows:
        text = row["Text"]
        for index, (pattern, replacement) in enumerate(rules, start=1):
            before = text
            text, matches = pattern.subn(replacement, text)
            if matches and text != before:
                changes.append({"Rule": index, "Pattern": pattern.pattern, "Descriptor": row.get("Descriptor", ""), "Before": before, "After": text, "Matches": matches})
        result.append({**row, "Text": text})
    return result, changes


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
    """Load task inputs without applying regex rules or running quality checks."""
    locale = project.locale
    folder = project.root / "translation" / locale
    reject_legacy_patch(folder)
    official = read_csv(project.root / "vanilla/languages" / locale / f"{locale}.csv", GAME_FIELDS)
    if override_rows is None:
        fixes = read_csv(folder / "fix.csv", TRANSLATION_FIELDS)
        fills = read_csv(folder / "fill.csv", TRANSLATION_FIELDS)
        expected_fixes, expected_fills = split_translations(fixes + fills, official)
        if fixes != expected_fixes or fills != expected_fills:
            raise ValueError(f"{folder}: wrong translation file; fix.csv requires nonempty official Text, fill.csv requires empty official Text")
    else:
        fixes, fills = split_translations(override_rows, official)
    work = fixes + fills
    source_path = project.root / "vanilla/languages/english/english.csv"
    english = read_csv(source_path, GAME_FIELDS) if require_source or source_path.exists() else []
    rendered = render_rows(work, official)
    translated = {row["Descriptor"]: row["Text"] for row in rendered}
    pending = [row for row in official if not row["Text"].strip()
               and not translated[row["Descriptor"]].strip()]
    return {"locale": locale, "folder": folder, "work": work, "fixes": fixes, "fills": fills, "official": official,
            "sources": {row["Descriptor"]: row for row in english}, "rendered": rendered,
            "pending": pending, "source_available": source_path.exists()}


def text_features(text):
    return {
        "placeholders": Counter(PLACEHOLDERS.findall(text)),
        "numbers": Counter(re.findall(r"[+-]?\d+(?:[.,]\d+)?%?", PLACEHOLDERS.sub("", text))),
        "linebreaks": (text.count("\\n"), text.count("\n")),
    }


def inspect_translation(project, override_rows=None):
    locale = project.locale
    data = load_translation(project, override_rows=override_rows)
    rules = load_regex(data["folder"] / "regex.csv")
    final, changes = regex_result(data["rendered"], rules)
    originals = {row["Descriptor"]: row for row in data["official"]}
    sources = data["sources"]
    issues = []

    def compare(row, reference, baseline=None, stage="patch"):
        key, text = row["Descriptor"], row["Text"]
        actual = text_features(text)
        expected = text_features(reference) if reference is not None else None
        inherited = text_features(baseline) if baseline is not None else None

        def issue(severity, code, message):
            issues.append({"Severity": severity, "Descriptor": key, "Code": code,
                           "Message": f"{stage}: {message}"})

        if reference and reference.strip() and not text.strip() and (baseline is None or baseline.strip()):
            issue("warning", "empty", "Text is empty")
        for code in ("placeholders", "numbers", "linebreaks"):
            if expected is None or actual[code] == expected[code] or (inherited is not None and actual[code] == inherited[code]):
                continue
            issue("error" if code == "placeholders" else "warning", code,
                  f"Expected {expected[code]}, found {actual[code]}")
        if stage == "patch" and reference is not None and locale != "english" and text.strip() == reference.strip() and re.search(r"[A-Za-z]{3}", reference):
            issue("warning", "same_as_english", "Text is identical to English")
        limit = row["CharLimit"]
        previous = baseline if baseline is not None else (reference or "")
        new_translation = baseline is None and stage == "patch"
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
    for before, after in zip(data["rendered"], final):
        if before["Text"] != after["Text"]:
            compare(after, before["Text"], stage="regex")
    return {**data, "final": final, "issues": issues, "regex_changes": changes, "rules": rules}


def save_report(project, data):
    """Write validation artifacts without printing command output."""
    folder = project.root / "work" / data["locale"]
    folder.mkdir(parents=True, exist_ok=True)
    write_csv(folder / "issues.csv", ["Severity", "Descriptor", "Code", "Message"], data["issues"])
    write_csv(folder / "regex-changes.csv", ["Rule", "Pattern", "Descriptor", "Before", "After", "Matches"], data["regex_changes"])
    report = {"locale": data["locale"], "entries": len(data["final"]), "overrides": len(data["work"]),
              "fixes": len(data["fixes"]), "fills": len(data["fills"]),
              "missing_translations": len(data["pending"]), "source_comparisons": data["source_available"],
              "errors": sum(i["Severity"] == "error" for i in data["issues"]),
              "warnings": sum(i["Severity"] == "warning" for i in data["issues"]),
              "issue_counts": dict(Counter(i["Code"] for i in data["issues"])),
              "regex": [{"rule": index, "pattern": pattern.pattern,
                         "entries": sum(c["Rule"] == index for c in data["regex_changes"]),
                         "matches": sum(c["Matches"] for c in data["regex_changes"] if c["Rule"] == index)}
                        for index, (pattern, _) in enumerate(data["rules"], start=1)]}
    (folder / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report
