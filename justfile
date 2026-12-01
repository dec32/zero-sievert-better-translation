set dotenv-load := true
set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-Command"]
set shell := ["sh", "-cu"]

python := if os() == "windows" { "python" } else { "python3" }

default:
    @just --list

# Import official files, seed missing translations, and sync progress.
init:
    {{python}} script/manage.py init

# Merge, check, report, and build the mod.
build:
    {{python}} script/manage.py build

# Rebuild and install the mod for local testing.
install:
    {{python}} script/manage.py install

# Summarize progress and quality checks.
status:
    {{python}} script/manage.py status

# Check final text and write issue and regex reports.
check:
    {{python}} script/manage.py check

# Export the next batch, optionally filtered by Descriptor prefix.
next limit="20" prefix="":
    {{python}} script/manage.py next --limit {{limit}} --prefix="{{prefix}}"

# Record a translation, review, or in-game verification state.
mark descriptor status:
    {{python}} script/manage.py mark --descriptor "{{descriptor}}" --status "{{status}}"

# Test the workflow.
test:
    {{python}} -m unittest discover -s tests
