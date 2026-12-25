"""Validate patch files in Git's active index, including partial commits."""
import csv
import io
import re
import subprocess
import sys

# Keep hooks usable in a fresh clone without the ignored vanilla data.
LANGUAGES = set("""
chinese_simplified chinese_traditional english french german italian japanese
korean polish pt_br russian spanish_es spanish_latam turkish
""".split())


def git(*args):
    return subprocess.check_output(["git", *args])


def staged_language():
    # Treat renames as deletion + addition so neither path escapes validation.
    paths = git("diff", "--cached", "--name-only", "--no-renames", "-z", "--").split(b"\0")
    paths = [p.decode("utf-8", "surrogateescape") for p in paths if p]
    patches = [p for p in paths if p.startswith("patch/")]
    if not patches:
        return None
    if len(patches) != len(paths):
        raise ValueError("Commit patch/ translations separately from other files.")
    languages = set()
    for path in patches:
        match = re.fullmatch(r"patch/([^/]+)/(fix|fill|guns)\.csv", path)
        if not match or match[1] not in LANGUAGES:
            raise ValueError(f"Expected patch/<official_language_id>/fix.csv, fill.csv or guns.csv, got {path!r}")
        languages.add(match[1])
    if len(languages) != 1:
        raise ValueError("Commit each language separately: " + ", ".join(sorted(languages)))
    return languages.pop()


def check_csv(path, data, seen):
    rows = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    if next(rows, None) != ["descriptor", "text", "note"]:
        raise ValueError(f"{path}: expected descriptor,text,note header")
    is_gun = path.endswith("/guns.csv")
    try:
        for row in rows:
            where = f"{path}:{rows.line_num}"
            if len(row) != 3 or not row[0].strip() or row[0] != row[0].strip() or any("\0" in v for v in row):
                raise ValueError(f"{where}: expected three fields and a nonblank, trimmed descriptor")
            key = row[0]
            if key in seen:
                raise ValueError(f"{where}: duplicate {key!r}, first seen at {seen[key]}")
            seen[key] = where
            if is_gun and not row[1].strip():
                raise ValueError(f"{where}: {key}: empty real gun name")
            if is_gun or path.endswith("/fix.csv"):
                text, note = row[1], row[2].strip()
                if not any(c.isalpha() for c in note) or note in (text.strip(), key):
                    reason = "weapon mapping" if is_gun else "fix"
                    raise ValueError(f"{where}: {key}: explain the {reason} in note")
    except csv.Error as error:
        raise ValueError(f"{path}:{rows.line_num}: {error}") from error


def check_index():
    language = staged_language()
    if not language:
        return
    seen = {}
    folder = f"patch/{language}/"
    for entry in git("ls-files", "--stage", "-z", "--", folder+"fix.csv", folder+"fill.csv", folder+"guns.csv").split(b"\0"):
        if not entry:
            continue
        info, name = entry.split(b"\t", 1)
        mode, oid, stage = info.split()
        path = name.decode()
        if mode not in (b"100644", b"100755") or stage != b"0":
            raise ValueError(f"{path}: expected a regular file without conflicts")
        check_csv(path, git("cat-file", "blob", oid.decode()), {} if path.endswith("/guns.csv") else seen)


if __name__ == "__main__":
    try:
        check_index()
    except (ValueError, OSError, csv.Error, subprocess.CalledProcessError) as error:
        sys.exit(f"Invalid staged changes: {error}")
