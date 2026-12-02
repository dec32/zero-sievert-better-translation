"""Language-independent review batches and persistent content-bound decisions."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

from localization import inspect_translation, load_regex, load_translation, read_csv, regex_result, write_csv

REVIEW_FIELDS = ["Descriptor", "Status", "Hash", "Note"]
REVIEW_STATUSES = ("accepted", "fixed", "deferred")


def text_hash(source, current):
    payload = json.dumps([source, current], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def load_review(project):
    data = load_translation(project, require_source=True)
    # Use the actual shipped text, including glossary expansion and regex effects.
    data["final"], data["regex_changes"] = regex_result(data["rendered"], load_regex(data["folder"] / "regex.csv"))
    path = data["folder"] / "review.csv"
    records = read_csv(path, REVIEW_FIELDS) if path.exists() else []
    for row in records:
        if row["Status"] not in REVIEW_STATUSES or not re.fullmatch(r"[0-9a-f]{12}", row["Hash"]):
            raise ValueError(f"{path}: {row['Descriptor']}: invalid review Status or Hash")
    saved = {row["Descriptor"]: row for row in records}
    official = {row["Descriptor"]: row for row in data["official"]}
    overrides = {row["Descriptor"]: row["Text"] for row in data["work"]}
    tasks = []
    for row in data["final"]:
        key = row["Descriptor"]
        source = data["sources"].get(key, {}).get("Text", "")
        digest = text_hash(source, row["Text"])
        previous = saved.get(key)
        state = "pending" if previous is None else (previous["Status"] if previous["Hash"] == digest else "stale")
        if not source.strip():
            state = "no_source"
        tasks.append({"Descriptor": key, "Hash": digest, "State": state, "Source": source,
                      "Official": official[key]["Text"], "Override": overrides.get(key), "Current": row["Text"],
                      "Context": row["Context"], "CharLimit": row["CharLimit"],
                      "Previous": previous, "RegexChanges": [c for c in data["regex_changes"] if c["Descriptor"] == key]})
    return {**data, "review_path": path, "records": saved, "tasks": tasks}


def review_status(project, prefix="", depth=2):
    if not 1 <= depth <= 20:
        raise ValueError("Use a depth between 1 and 20")
    data = load_review(project)
    tasks = [task for task in data["tasks"] if task["Descriptor"].startswith(prefix)]
    counts = Counter(task["State"] for task in tasks)
    states = ("pending", "stale", "accepted", "fixed", "deferred", "no_source")
    print(f"{project.locale}: {len(tasks)} entries; " + ", ".join(f"{s}={counts[s]}" for s in states))
    groups = {}
    for task in tasks:
        group = ".".join(task["Descriptor"].split(".")[:depth])
        groups.setdefault(group, Counter())[task["State"]] += 1
    for group, tally in sorted(groups.items()):
        print(f"{group}: " + ", ".join(f"{s}={tally[s]}" for s in states if tally[s]))
    orphaned = set(data["records"]) - {task["Descriptor"] for task in data["tasks"]}
    if orphaned:
        print(f"{len(orphaned)} saved records refer to removed Descriptors; retained in {data['review_path']}")
    print(f"Persistent review state: {data['review_path']}")
    return dict(counts)


def review_next(project, limit=30, prefix="", state="pending", descriptors=(), output=None):
    if not 1 <= limit <= 200:
        raise ValueError("Use a limit between 1 and 200")
    if state not in ("pending", "deferred", "all"):
        raise ValueError("Use state pending, deferred, or all")
    data = load_review(project)
    requested = set(descriptors)
    unknown = requested - {task["Descriptor"] for task in data["tasks"]}
    if unknown:
        raise ValueError("Unknown Descriptor: " + ", ".join(sorted(unknown)))
    allowed = {"pending", "stale"} if state == "pending" else {"deferred"}
    candidates = [task for task in data["tasks"] if task["Descriptor"].startswith(prefix)
                  and (not requested or task["Descriptor"] in requested)
                  and task["State"] != "no_source" and (state == "all" or task["State"] in allowed)]
    tasks = candidates[:limit]
    folder = project.root / "work" / project.locale
    batch = Path(output) if output is not None else folder / "review-next.json"
    if batch.suffix != ".json":
        raise ValueError("Review output must have a .json extension")
    decisions = batch.with_suffix(".csv") if output is not None else folder / "review-decisions.csv"
    if decisions.resolve() == data["review_path"].resolve():
        raise ValueError("Choose another batch output; translation/<lang>/review.csv is the authoritative state file")
    if decisions.exists():
        previous = read_csv(decisions, REVIEW_FIELDS)
        unsaved = [row["Descriptor"] for row in previous if row["Status"] and data["records"].get(row["Descriptor"]) != row]
        if unsaved:
            raise ValueError(f"Unrecorded decisions in {decisions}; record them first or choose --output for a separate batch")
    batch.parent.mkdir(parents=True, exist_ok=True)
    batch.write_text(json.dumps({"locale": project.locale, "tasks": tasks, "glossary": data["glossary"]},
                                ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_csv(decisions, REVIEW_FIELDS, [{"Descriptor": t["Descriptor"], "Status": "", "Hash": t["Hash"], "Note": ""} for t in tasks])
    print(f"Selected {len(tasks)} of {len(candidates)} review entries: {batch}")
    print(f"Fill Status and Note in {decisions}; blank statuses are skipped. Unrecorded decisions are protected from export overwrites.")
    return tasks


def review_record(project, input_path):
    """Record only decisions made against the current text; never advance hashes silently."""
    rows = read_csv(input_path, REVIEW_FIELDS)
    decisions = [row for row in rows if row["Status"]]
    if not decisions:
        raise ValueError("No review decisions; fill Status with accepted, fixed, or deferred")
    data = load_review(project)
    tasks = {task["Descriptor"]: task for task in data["tasks"]}
    changed = {row["Descriptor"] for row in data["work"]} | {row["Descriptor"] for row in data["regex_changes"]}
    validation = inspect_translation(project)
    errors = {item["Descriptor"] for item in validation["issues"] if item["Severity"] == "error"}
    for row in decisions:
        key = row["Descriptor"]
        if key not in tasks:
            raise ValueError(f"Unknown Descriptor: {key}")
        task = tasks[key]
        if row["Status"] not in REVIEW_STATUSES:
            raise ValueError(f"{key}: invalid Status; use accepted, fixed, or deferred")
        if row["Hash"] != task["Hash"]:
            raise ValueError(f"{key}: text changed since export; export it again and inspect the current text before recording")
        if task["State"] == "no_source":
            raise ValueError(f"{key}: English source is empty")
        if row["Status"] == "deferred" and not row["Note"].strip():
            raise ValueError(f"{key}: deferred decisions need a Note explaining what is unresolved")
        if row["Status"] in ("accepted", "fixed") and (key in errors or not task["Current"].strip()):
            raise ValueError(f"{key}: resolve empty text or blocking validation errors first")
        if row["Status"] == "fixed" and (key not in changed or task["Current"] == task["Official"]):
            raise ValueError(f"{key}: fixed requires a patch or regex correction that changes official text")
    records = data["records"]
    records.update((row["Descriptor"], row) for row in decisions)
    order = {task["Descriptor"]: index for index, task in enumerate(data["tasks"])}
    saved = sorted(records.values(), key=lambda row: (order.get(row["Descriptor"], len(order)), row["Descriptor"]))
    path = data["review_path"]
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".review-", suffix=".csv", delete=False) as handle:
            temporary = Path(handle.name)
        write_csv(temporary, REVIEW_FIELDS, saved)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    print(f"Recorded {len(decisions)} decisions: {path}")
    return decisions
