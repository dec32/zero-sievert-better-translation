"""Validate the commit title against the active Git index."""
from pathlib import Path
import re
import subprocess
import sys
import unicodedata

from pre_commit import staged_language

TITLE = re.compile(
    r"(?:translation\((?P<lang>[a-z][a-z0-9_]*)\)"
    r"|(?:feat|fix|refactor|docs|chore)(?:\([a-zA-Z0-9][a-zA-Z0-9._/-]*\))?)"
    r": (?P<description>.+)"
)
HAN = r"[\u3400-\u9fff]"
KANA = r"[ぁ-ゖァ-ヺｦ-ﾝ]"
HANGUL = r"[가-힣]"
# High-confidence forms common in translation titles. Shared forms are ambiguous.
SIMPLIFIED = "译简体补齐统为语术阵营标点错别项对话调战强盗"
TRADITIONAL = "譯簡體補齊統為語術陣營標點錯別項對話調戰強盜"


def check_language(lang, text):
    if lang in ("chinese_simplified", "chinese_traditional"):
        if not re.search(HAN, text):
            raise ValueError("Use Chinese in the translation description.")
        unexpected = TRADITIONAL if lang == "chinese_simplified" else SIMPLIFIED
        found = sorted(set(text).intersection(unexpected))
        if found:
            print(f"Warning: check {lang} character forms: {''.join(found)}", file=sys.stderr)
    elif lang == "japanese":
        if not re.search(KANA, text):
            if not re.search(HAN, text):
                raise ValueError("Use Japanese in the translation description.")
            print("Warning: no kana detected. Please verify the Japanese title.", file=sys.stderr)
    elif lang == "korean":
        if not re.search(HANGUL, text):
            raise ValueError("Use Korean in the translation description.")
    elif lang == "russian":
        if not re.search("[А-Яа-яЁё]", text):
            raise ValueError("Use Russian in the translation description.")
    elif not any(c.isalpha() and "LATIN" in unicodedata.name(c, "") for c in text):
        raise ValueError(f"Use {lang or 'English'} in the description.")
    elif not lang and re.search("|".join((HAN, KANA, HANGUL)), text):
        print("Warning: verify that the description is in English.", file=sys.stderr)


def validate(title, staged):
    normalized = re.sub(r"^([^:：]+)：[ \t]*", r"\1: ", title, count=1)
    match = TITLE.fullmatch(normalized)
    if not match:
        raise ValueError("Expected translation(<language_id>): <description> or "
                         "feat|fix|refactor|docs|chore[(scope)]: <English description>.")
    lang, text = match["lang"], match["description"]
    if lang != staged:
        if staged:
            raise ValueError(f"Staged translations require translation({staged}): <description>.")
        raise ValueError("Translation titles require staged patch files for the same language.")
    if text != text.strip() or text.endswith((".", "。", "．")):
        raise ValueError("Remove surrounding whitespace and the final period.")
    if any(unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp") for c in text):
        raise ValueError("Remove control and invisible formatting characters from the title.")
    check_language(lang, text)
    return normalized


def main(path):
    message = path.read_bytes().decode("utf-8")
    title = re.split(r"[\r\n]", message, maxsplit=1)[0]
    normalized = validate(title, staged_language())
    if normalized != title:
        path.write_bytes((normalized + message[len(title):]).encode("utf-8"))
        print("Normalized the full-width commit title separator to ': '.", file=sys.stderr)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: commit-msg <message-file>")
    try:
        main(Path(sys.argv[1]))
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"Invalid commit title: {error} See CONTRIBUTING.md.")
