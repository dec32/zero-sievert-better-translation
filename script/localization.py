"""Shared translation data, rendering, validation, and report storage."""
from collections import Counter
import csv
import io
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Optional
import re

GAME_FIELDS = ["Number", "Descriptor", "Context", "CharLimit", "Text"]
TRANSLATION_FIELDS = ["descriptor", "text", "note"]
WORK_FIELDS = ["descriptor", "source", "vanilla", "reference", "patched", "context", "note"]
PLACEHOLDERS = re.compile(r"\[[A-Z][A-Z0-9_]*\]|%(?:\d+\$)?[-+#0]*\d*(?:\.\d+)?[sdif]|</?[A-Za-z_][A-Za-z0-9_]*(?:=[^<>]*)?>")

# Keep reviewed Taiwanese terms and transliterations intact. Never exempt an
# entire descriptor or a character like 里 that can be wrong in another word.
TRADITIONAL_PROTECTED = re.compile(
    rf"({PLACEHOLDERS.pattern}|背包|游標|工作台|電台|月台|轉台|槍托|茶杯托|"
    r"干擾|了解|搜集|散布|遍布|狗娘養|這只會|扎科夫|維克托|托馬|阿納托利|"
    r"鮑里索夫|格里戈里|斯皮里東|基里爾|烏里揚諾夫|里亞博伊|傑弗里|埃里克|格雷戈里|"
    r"佐洛采夫|阿加普采夫|達尼利采夫|葉列梅采夫|舒瓦利采夫)"
)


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
                         ("chinese_traditional", "中文（繁體）")):
        if locale in languages:
            languages[locale] = {**languages[locale], "display_name": name}
    return languages


def read_csv(path, fields, key_field=None):
    key_field = key_field or ("Descriptor" if "Descriptor" in fields else fields[0])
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
    path.write_bytes(csv_bytes(fields, rows))


def csv_bytes(fields, rows):
    handle = io.StringIO(newline="")
    writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return handle.getvalue().encode("utf-8-sig")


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


def reject_legacy_patch(folder):
    if (folder / "patch.csv").exists():
        raise ValueError(f"{folder / 'patch.csv'}: legacy input; migrate it to descriptor,text,note fix.csv and fill.csv")


def load_translation(project, require_source=False, patch_inputs=None):
    """Read saved patch roles, or validate a complete proposed pair of patches."""
    locale = project.locale
    folder = project.root / "patch" / locale
    reject_legacy_patch(folder)
    official = read_csv(project.root / "vanilla/languages" / locale / f"{locale}.csv", GAME_FIELDS)
    def read_patch(name):
        path = folder / name
        return read_csv(path, TRANSLATION_FIELDS) if path.exists() else []

    stored_fixes, stored_fills = read_patch("fix.csv"), read_patch("fill.csv")
    input_fixes, input_fills = patch_inputs if patch_inputs is not None else (stored_fixes, stored_fills)
    stored = input_fixes + input_fills
    known = {row["Descriptor"] for row in official}
    seen = set()
    for row in stored:
        if set(row) != set(TRANSLATION_FIELDS):
            raise ValueError("Patch rows require descriptor,text,note")
        if not row["descriptor"] or row["descriptor"] in seen:
            raise ValueError(f"{row['descriptor']}: duplicate translation across fix.csv and fill.csv")
        seen.add(row["descriptor"])
    originals = {row["Descriptor"]: row for row in official}
    active_fixes = [row for row in input_fixes if row["descriptor"] in known]
    active_fills = [row for row in input_fills if row["descriptor"] in known]
    fixes = [row for row in active_fixes if originals[row["descriptor"]]["Text"].strip()]
    invalid_fixes = [row for row in active_fixes if not originals[row["descriptor"]]["Text"].strip()]
    fills = [row for row in active_fills if not originals[row["descriptor"]]["Text"].strip()]
    stale = [row for row in active_fills if originals[row["descriptor"]]["Text"].strip()]
    obsolete = [row for row in stored if row["descriptor"] not in known]
    work = [{"Descriptor": row["descriptor"], "Text": row["text"]} for row in active_fixes + active_fills]
    source_path = project.root / "vanilla/languages/english/english.csv"
    english = read_csv(source_path, GAME_FIELDS) if require_source or source_path.exists() else []
    rendered = render_rows(work, official)
    translated = {row["Descriptor"]: row["Text"] for row in rendered}
    pending = [row for row in official if not row["Text"].strip()
               and not translated[row["Descriptor"]].strip()]
    return {"locale": locale, "folder": folder, "work": work, "fixes": fixes, "fills": fills, "official": official,
            "stored_fixes": stored_fixes, "stored_fills": stored_fills,
            "input_fixes": input_fixes, "input_fills": input_fills,
            "obsolete": obsolete, "stale": stale, "invalid_fixes": invalid_fixes,
            "sources": {row["Descriptor"]: row for row in english}, "rendered": rendered, "final": rendered,
            "pending": pending, "source_available": source_path.exists()}


def text_features(text):
    return {
        "placeholders": Counter(PLACEHOLDERS.findall(text)),
        "numbers": Counter(re.findall(r"[+-]?\d+(?:[.,]\d+)?%?", PLACEHOLDERS.sub("", text))),
        "linebreaks": (text.count("\\n"), text.count("\n")),
    }


def traditional_issues(rows):
    """Compare visible final text with Taiwan character conversion, without rewriting it."""
    try:
        from opencc import OpenCC
        taiwan = OpenCC("s2tw")
        simplified = OpenCC("t2s")
    except (ImportError, OSError, RuntimeError) as error:
        raise ValueError("Traditional Chinese checks require OpenCC (s2tw and t2s). "
                         "Run python -m pip install -r requirements.txt") from error

    def suggest(part):
        if not part:
            return part
        direct = taiwan.convert(part)
        # OpenCC may only recognize the fully simplified phrase (輕松 -> 轻松).
        # Never replace already traditional characters via a lossy round trip.
        simple = simplified.convert(part)
        if simple == part:
            return direct
        contextual = taiwan.convert(simple)
        if not len(part) == len(direct) == len(simple) == len(contextual):
            return direct
        return "".join(alt if src == sim == dst else dst
                       for src, sim, dst, alt in zip(part, simple, direct, contextual))

    for row in rows:
        text = row["Text"]
        parts = TRADITIONAL_PROTECTED.split(text)
        parts[::2] = map(suggest, parts[::2])
        candidate = "".join(parts)
        if text == candidate:
            continue
        # s2tw normally preserves length. Show each changed region in context
        # and keep the full comparison if a dictionary changes the alignment.
        spans = []
        if len(text) != len(candidate):
            spans.append((0, max(len(text), len(candidate))))
        else:
            for i, (before, after) in enumerate(zip(text, candidate)):
                if before == after:
                    continue
                start = max(0, i - 2)
                if spans and start <= spans[-1][1]:
                    start, _ = spans.pop()
                spans.append((start, i + 3))
        changes = ", ".join(f"{text[a:b]!r} -> {candidate[a:b]!r}" for a, b in spans)
        yield {"Severity": "warning", "Descriptor": row["Descriptor"], "Code": "opencc",
               "Message": f"Review possible Simplified Chinese (s2tw): {changes}"}


def inspect_translation(project, patch_inputs=None):
    locale = project.locale
    data = load_translation(project, patch_inputs=patch_inputs)
    originals = {row["Descriptor"]: row for row in data["official"]}
    sources = data["sources"]
    issues = []
    for row in data["input_fixes"]:
        key, text, note = row["descriptor"], row["text"], row["note"].strip()
        if not any(c.isalpha() for c in note) or note in (text.strip(), key):
            issues.append({"Severity": "error", "Descriptor": key, "Code": "fix_note",
                           "Message": "Explain in note why this fix overrides the official text."})
    for row in data["stale"]:
        issues.append({"Severity": "warning", "Descriptor": row["descriptor"], "Code": "stale",
                       "Message": "Official text now exists; fill retained. Compare vanilla and patched in the worksheet before saving with just patch."})
    for row in data["invalid_fixes"]:
        issues.append({"Severity": "error", "Descriptor": row["descriptor"], "Code": "invalid_fix",
                       "Message": "Official text is empty; fix retained. Resolve in the worksheet and save with just patch."})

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

    if locale == "chinese_traditional":
        issues.extend(traditional_issues(data["rendered"]))

    for row in data["rendered"]:
        key = row["Descriptor"]
        original = originals[key]["Text"]
        if row["Text"] == original:
            continue
        source = sources.get(key)
        compare(row, source["Text"] if source is not None else None,
                baseline=original if original.strip() else None)
    return {**data, "issues": issues}
