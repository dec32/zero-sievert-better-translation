"""Validate commit titles and normalize their full-width colon separator."""
from pathlib import Path
import re
import sys

TYPES = r"(?:feat|fix|refactor|docs|chore)"
SCOPE = r"\([^()\s:：]+\)"
TITLE = re.compile(
    rf"(?:translation\([a-z][a-z0-9_]*\)|{TYPES}(?:{SCOPE})?): (?P<description>\S(?:.*\S)?)"
)


def main():
    if len(sys.argv) != 2:
        print("Usage: commit-msg <message-file>", file=sys.stderr)
        return 1
    path = Path(sys.argv[1])
    try:
        message = path.read_bytes().decode("utf-8")
        lines = message.splitlines(keepends=True)
        title = lines[0].rstrip("\r\n") if lines else ""
        normalized = re.sub(r"^([^:：\r\n]+)：[ \t]*", r"\1: ", title, count=1)
        match = TITLE.fullmatch(normalized)
        if match is None or match["description"].endswith((".", "。")):
            print(
                "Invalid commit title. Follow CONTRIBUTING.md:\n"
                "  translation(<language_id>): <description in that language>\n"
                "  feat|fix|refactor|docs|chore[(scope)]: <English description>\n"
                "Use exactly ': ' before a nonempty description, no surrounding "
                "whitespace, and no final period.\n"
                "Translation commits require a lowercase language ID scope "
                "(for example, chinese_simplified).",
                file=sys.stderr,
            )
            return 1
        if normalized != title:
            lines[0] = normalized + lines[0][len(title):]
            path.write_bytes("".join(lines).encode("utf-8"))
            print("Normalized the full-width commit title separator to ': '.", file=sys.stderr)
    except (OSError, UnicodeError) as error:
        print(f"Cannot validate commit message: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
