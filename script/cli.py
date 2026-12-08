"""Local translation commands. Steam publishing uses Python's standard library."""
from dataclasses import replace
import argparse
import os
from pathlib import Path
import re
import sys

import build
import review
import workflow
import upstream
import release
from localization import Project, load_languages


def settings(root, allow_uninitialized=False):
    env = {}
    path = root / ".env"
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
    game = Path(game_dir).expanduser() if game_dir else None
    project = Project(root=root, locale=locale, game=game)
    config = root / "vanilla/languages.json"
    language_dir = root / "vanilla/languages"
    if not config.exists():
        game_config = game / "ZS_vanilla/gamedata/languages.json" if game is not None else None
        if game_config is not None and game_config.is_file():
            config = game_config
            language_dir = game / "ZS_vanilla/languages"
        elif allow_uninitialized:
            return project
        else:
            raise ValueError("Official language files are unavailable; set GAME_DIR in .env and run just sync")
    languages = load_languages(config, language_dir)
    if locale not in languages:
        raise ValueError(f"Unknown TARGET_LANG {locale}; choose an official language ID from {config}")
    name = languages[locale]["display_name"]
    return replace(project, name=name)


def print_report(project, data):
    """Present validation results; saving artifacts belongs to the shared module."""
    errors = sum(item["Severity"] == "error" for item in data["issues"])
    warnings = len(data["issues"]) - errors
    print(f"{project.locale}: {len(data['final'])} entries, {len(data['fixes'])} fixes, {len(data['fills'])} fills, {len(data['pending'])} missing translations")
    if not data["source_available"]:
        print("English source CSV is absent; source comparisons skipped. Import it before running just next.")
    print(f"Checks: {errors} errors, {warnings} warnings. Reports: {project.root / 'work' / project.locale}")
    for item in sorted(data["issues"], key=lambda item: item["Severity"] != "error")[:5]:
        print(f"{item['Severity'].upper()} {item['Descriptor']} [{item['Code']}]: {item['Message']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("build", "install", "status", "check"):
        commands.add_parser(name)
    release_parser = commands.add_parser("release", help="Build and publish to GitHub or Steam Workshop")
    release_parser.add_argument("target", nargs="?", choices=("github", "steam"), default="github")
    commands.add_parser("push-meta", help="Synchronize all Steam page titles, descriptions and tags from metadata/steam.toml")
    sync_parser = commands.add_parser("sync", help="Import official data without downgrading the locked Steam build")
    sync_parser.add_argument("--build-id", help="Verified Steam Build ID for standalone depot imports")
    next_parser = commands.add_parser("next", help="Export missing translations with English source")
    next_parser.add_argument("--limit", type=int, default=20)
    next_parser.add_argument("--prefix", default="")
    next_parser.add_argument("--descriptor", action="append", default=[])
    groups_parser = commands.add_parser("groups", help="Count missing translations by Descriptor prefix")
    groups_parser.add_argument("--depth", type=int, default=3)
    groups_parser.add_argument("--prefix", default="")
    apply_parser = commands.add_parser("apply", help="Validate a Descriptor,Text batch and route to fix.csv or fill.csv by official text")
    apply_parser.add_argument("input", type=Path)
    review_parser = commands.add_parser("review", help="Export review batches and save local decisions")
    review_commands = review_parser.add_subparsers(dest="review_command", required=True)
    review_status = review_commands.add_parser("status")
    review_status.add_argument("--prefix", default="")
    review_status.add_argument("--depth", type=int, default=2)
    review_next = review_commands.add_parser("next")
    review_next.add_argument("--limit", type=int, default=30)
    review_next.add_argument("--prefix", default="")
    review_next.add_argument("--state", choices=["pending", "deferred", "all"], default="pending")
    review_next.add_argument("--descriptor", action="append", default=[])
    review_next.add_argument("--output", type=Path, help="Custom batch JSON path; decisions use the same stem with .csv")
    review_record = review_commands.add_parser("record")
    review_record.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        project = settings(Path(__file__).resolve().parents[1], allow_uninitialized=args.command == "status")
        if args.command == "sync":
            upstream.sync(project, args.build_id)
            return 0
        if args.command == "push-meta":
            from steam_metadata import sync as sync_metadata
            sync_metadata(project, "push")
            return 0
        folder = project.root / "patch" / project.locale
        official = project.root / "vanilla/languages" / project.locale / f"{project.locale}.csv"
        if official.is_file() and (folder / "fix.csv").exists() and (folder / "fill.csv").exists():
            workflow.progress(project)
        if args.command == "review":
            if args.review_command == "next":
                review.review_next(project, args.limit, args.prefix, args.state, args.descriptor, args.output)
            elif args.review_command == "status":
                review.review_status(project, args.prefix, args.depth)
            else:
                review.review_record(project, args.input)
        elif args.command == "next":
            workflow.next_tasks(project, args.limit, args.prefix, args.descriptor)
        elif args.command == "groups":
            workflow.task_groups(project, args.depth, args.prefix)
        elif args.command == "apply":
            workflow.apply_translations(project, args.input)
        elif args.command in ("build", "install"):
            result = getattr(build, args.command)(project)
            for data in result["translations"]:
                print_report(replace(project, locale=data["locale"]), data)
            print(f"Release: {result['target']}")
            print(f"Archive: {result['archive']}")
            for package in result["packages"]:
                print(f"Built: {package['target']} ({package['name']})")
                for language in package["languages"]:
                    print(f"  Language: {language['name']}")
            if "installed" in result:
                for target in result["installed"]:
                    print(f"Installed: {target}")
                print("Enable BetterTrans, then select or reselect your preferred language in the game's language settings to reload its text.")
        elif args.command == "release":
            result = release.release(project, args.target)
            for data in result["translations"]:
                print_report(replace(project, locale=data["locale"]), data)
            print(f"Release: {result['target']}")
            print(f"Archive: {result['archive']}")

        elif args.command == "check":
            print_report(project, workflow.check(project))
        else:
            getattr(workflow, args.command)(project)
    except (OSError, ValueError, KeyError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
