"""Language-independent review batches and persistent content-bound decisions."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

from localization import inspect_translation, load_translation, read_csv, write_csv

REVIEW_FIELDS = ["Descriptor", "Status", "Hash", "Note"]
REVIEW_STATUSES = ("deferred", "fixed", "accepted")


def validate_record(row):
    key, status = row["Descriptor"], row["Status"]
    if status not in REVIEW_STATUSES:
        raise ValueError(f"{key}: invalid Status; use deferred, fixed, or accepted")
    if not re.fullmatch(r"[0-9a-f]{12}", row["Hash"]):
        raise ValueError(f"{key}: invalid review Hash")
    if status == "accepted" and row["Note"] != "":
        raise ValueError(f"{key}: accepted decisions must have an empty Note")
    if status in ("deferred", "fixed") and not row["Note"].strip():
        raise ValueError(f"{key}: {status} decisions need a Note explaining the issue and evidence")


def order_records(records, official):
    order = {row["Descriptor"]: index for index, row in enumerate(official)}
    return sorted(records, key=lambda row: (REVIEW_STATUSES.index(row["Status"]),
                  order.get(row["Descriptor"], len(order)), row["Descriptor"]))


def text_hash(source, current, official="", context="", char_limit="", source_context="", source_char_limit=""):
    payload = json.dumps(["review-v2", source, official, current, context, char_limit,
                          source_context, source_char_limit], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def load_review(project):
    data = load_translation(project, require_source=True)
    path = data["folder"] / "review.csv"
    records = read_csv(path, REVIEW_FIELDS) if path.exists() else []
    for row in records:
        validate_record(row)
    saved = {row["Descriptor"]: row for row in records}
    official = {row["Descriptor"]: row for row in data["official"]}
    overrides = {row["Descriptor"]: row["Text"] for row in data["work"]}
    tasks = []
    for row in data["final"]:
        key = row["Descriptor"]
        source_row = data["sources"].get(key, {})
        source = source_row.get("Text", "")
        digest = text_hash(source, row["Text"], official[key]["Text"], row["Context"], row["CharLimit"],
                           source_row.get("Context", ""), source_row.get("CharLimit", ""))
        previous = saved.get(key)
        state = "pending" if previous is None else (previous["Status"] if previous["Hash"] == digest else "stale")
        if not source.strip():
            state = "no_source"
        tasks.append({"Descriptor": key, "Hash": digest, "State": state, "Source": source,
                      "Official": official[key]["Text"], "Override": overrides.get(key), "Current": row["Text"],
                      "Context": row["Context"], "CharLimit": row["CharLimit"],
                      "SourceContext": source_row.get("Context", ""),
                      "SourceCharLimit": source_row.get("CharLimit", ""),
                      "Previous": previous})
    return {**data, "review_path": path, "records": saved, "tasks": tasks}


def review_status(project, prefix="", depth=2):
    if not 1 <= depth <= 20:
        raise ValueError("Use a depth between 1 and 20")
    data = load_review(project)
    tasks = [task for task in data["tasks"] if task["Descriptor"].startswith(prefix)]
    counts = Counter(task["State"] for task in tasks)
    states = ("pending", "stale", *REVIEW_STATUSES, "no_source")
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
    if state == "pending":
        candidates.sort(key=lambda task: task["State"] != "stale")
    tasks = candidates[:limit]
    if not tasks:
        deferred = sum(task["State"] == "deferred" for task in data["tasks"])
        print(f"No review entries match state={state!r}, prefix={prefix!r}. Nothing exported.")
        if state == "pending" and deferred:
            print(f"{deferred} deferred entries remain; use just review 30 '{prefix}' deferred to revisit them.")
        return []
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
            history = decisions.parent / "review-history"
            history.mkdir(parents=True, exist_ok=True)
            backup = Path(tempfile.mkdtemp(prefix=decisions.stem + "-", dir=history))
            shutil.copy2(decisions, backup / decisions.name)
            if batch.exists():
                shutil.copy2(batch, backup / batch.name)
            print(f"Preserved previous batch with {len(unsaved)} unrecorded or superseded decisions in {backup}; exporting a separate current batch.")
    batch.parent.mkdir(parents=True, exist_ok=True)
    batch.write_text(json.dumps({"locale": project.locale, "tasks": tasks},
                                ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_csv(decisions, REVIEW_FIELDS, [{"Descriptor": t["Descriptor"], "Status": "", "Hash": t["Hash"], "Note": ""} for t in tasks])
    print(f"Selected {len(tasks)} of {len(candidates)} review entries: {batch}")
    print(f"Fill Status in {decisions}; Note is required for deferred/fixed and forbidden for accepted. Blank statuses are skipped. Previous unrecorded batches are backed up before replacement.")
    return tasks


def review_record(project, input_path):
    """Record only decisions made against the current text; never advance hashes silently."""
    rows = read_csv(input_path, REVIEW_FIELDS)
    decisions = [row for row in rows if row["Status"]]
    if not decisions:
        raise ValueError("No review decisions; fill Status with accepted, fixed, or deferred")
    data = load_review(project)
    tasks = {task["Descriptor"]: task for task in data["tasks"]}
    changed = {row["Descriptor"] for row in data["work"]}
    validation = inspect_translation(project)
    errors = {item["Descriptor"] for item in validation["issues"] if item["Severity"] == "error"}
    for row in decisions:
        key = row["Descriptor"]
        if key not in tasks:
            raise ValueError(f"Unknown Descriptor: {key}")
        task = tasks[key]
        validate_record(row)
        if row["Hash"] != task["Hash"]:
            raise ValueError(f"{key}: text changed since export; export it again and inspect the current text before recording")
        if task["State"] == "no_source":
            raise ValueError(f"{key}: English source is empty")
        if row["Status"] in ("accepted", "fixed") and (key in errors or not task["Current"].strip()):
            raise ValueError(f"{key}: resolve empty text or blocking validation errors first")
        if row["Status"] == "fixed" and (key not in changed or task["Current"] == task["Official"]):
            raise ValueError(f"{key}: fixed requires a fix or fill correction that changes official text")
    records = data["records"]
    records.update((row["Descriptor"], row) for row in decisions)
    saved = order_records(records.values(), data["official"])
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
