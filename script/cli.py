"""Edit translation worksheets, save clean patches, build and publish BetterTrans."""
from dataclasses import replace
import argparse
import os
from pathlib import Path
import re
import sys

import build
import workflow
import upstream
import release
from localization import Project, load_languages


def settings(root, allow_uninitialized=False, load_catalog=True, locale=None):
    env = {}
    path = root / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                key, value = line.split("=", 1)
                env[key.strip()] = value.strip().strip('"').strip("'")
    locale = locale or os.environ.get("TARGET_LANG", env.get("TARGET_LANG", "chinese_simplified"))
    if not re.fullmatch(r"[A-Za-z0-9_-]+", locale):
        raise ValueError("Invalid target language")
    game_dir = os.environ.get("GAME_DIR", env.get("GAME_DIR"))
    game = Path(game_dir).expanduser() if game_dir else None
    project = Project(root=root, locale=locale, game=game)
    if not load_catalog:
        return project
    config = root / "vanilla/languages.json"
    language_dir = root / "vanilla/languages"
    if not config.exists():
        game_config = game / "ZS_vanilla/gamedata/languages.json" if game is not None else None
        if game_config is not None and game_config.is_file():
            config, language_dir = game_config, game / "ZS_vanilla/languages"
        elif allow_uninitialized:
            return project
        else:
            raise ValueError("Official language files unavailable; set GAME_DIR and run just sync")
    languages = load_languages(config, language_dir)
    if locale not in languages:
        raise ValueError(f"Unknown language {locale}; choose an official language ID from {config}")
    return replace(project, name=languages[locale]["display_name"])


def print_report(project, data):
    errors = sum(item["Severity"] == "error" for item in data["issues"])
    warnings = len(data["issues"]) - errors
    print(f"{project.locale}: {len(data['final'])} entries, fixed={len(data['fixes'])}, "
          f"filled={len(data['fills'])}, stale={len(data['stale'])}, missing={len(data['pending'])}")
    if not data["source_available"]:
        print("English source unavailable; source comparisons skipped. Run just sync.")
    print(f"Checks: {errors} errors, {warnings} warnings.")
    if project.locale == "chinese_traditional":
        flagged = sum(item["Code"] == "opencc" for item in data["issues"])
        print(f"OpenCC: {flagged} of {len(data['final'])} entries to review.")
    for item in sorted(data["issues"], key=lambda item: item["Severity"] != "error"):
        print(f"{item['Severity'].upper()} {item['Descriptor']} [{item['Code']}]: {item['Message']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("build", "uninstall", "status"):
        commands.add_parser(name)
    install = commands.add_parser("install")
    install.add_argument("-r", "--real-gun-names", action="store_true",
                         help="Apply optional guns.csv names to local installations only")
    for name, help_text in (("work", "Generate or resume a full translation worksheet"),
                            ("check", "Validate the current worksheet without changing patches"),
                            ("patch", "Confirm the complete worksheet and save clean fix/fill diffs")):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("lang", nargs="?", default="", help="Official language ID; defaults to TARGET_LANG")
        if name == "work":
            command.add_argument("--refresh", action="store_true", help="Regenerate from saved patches, replacing unsaved translation edits")
    release_parser = commands.add_parser("release", help="Build and publish to GitHub or Steam")
    release_parser.add_argument("target", nargs="?", choices=("github", "steam"), default="github")
    commands.add_parser("push-meta", help="Synchronize localized Steam page metadata")
    sync_parser = commands.add_parser("sync", help="Import official data and build lock without modifying work or patch")
    sync_parser.add_argument("--build-id", help="Verified Steam Build ID for standalone depot imports")
    args = parser.parse_args()
    try:
        project = settings(Path(__file__).resolve().parents[1], allow_uninitialized=args.command == "status",
                           load_catalog=args.command not in ("uninstall", "status"),
                           locale=getattr(args, "lang", None))
        if args.command == "sync":
            upstream.sync(project, args.build_id)
        elif args.command == "status":
            workflow.status(project)
        elif args.command == "work":
            workflow.generate_work(project, args.refresh)
        elif args.command in ("check", "patch"):
            result = workflow.check(project) if args.command == "check" else workflow.save_patch(project)
            print_report(project, result)
            if any(i["Severity"] == "error" for i in result["issues"]):
                return 1
        elif args.command == "uninstall":
            result = build.uninstall(project)
            for target in result["uninstalled"]:
                print(f"Uninstalled: {target}")
            if not result["uninstalled"]:
                print("BetterTrans is not installed in either local mod directory.")
        elif args.command == "push-meta":
            from steam_metadata import sync as sync_metadata
            sync_metadata(project, "push")
        else:
            if args.command == "release":
                result = release.release(project, args.target)
            elif args.command == "install":
                result = build.install(project, real_gun_names=args.real_gun_names)
                if args.real_gun_names:
                    print("Installed with real gun names.")
            else:
                result = build.build(project)
            for data in result["translations"]:
                print_report(replace(project, locale=data["locale"]), data)
            print(f"Release: {result['target']}\nArchive: {result['archive']}")
            for target in result.get("installed", []):
                print(f"Installed: {target}")
            if result.get("installed"):
                print("Enable BetterTrans and reselect your language in the game to reload its text.")
    except (OSError, ValueError, KeyError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
