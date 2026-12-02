set dotenv-load := true
set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-Command"]
set shell := ["sh", "-cu"]

python := if os() == "windows" { "python" } else { "python3" }

default:
    @just --list

# Import official files if needed and create an empty patch if absent.
init:
    {{python}} script/cli.py init

# Merge, check, report, and build the mod.
build:
    {{python}} script/cli.py build

# Rebuild and install the mod for local testing.
install:
    {{python}} script/cli.py install

# Show counts without running checks or writing reports.
status:
    {{python}} script/cli.py status

# Check final text and write issue and regex reports.
check:
    {{python}} script/cli.py check

# Export missing translations with English source, optionally filtered by Descriptor prefix.
next limit="20" prefix="":
    {{python}} script/cli.py next --limit {{limit}} --prefix="{{prefix}}"

# Count missing translations by Descriptor depth, optionally filtered by prefix.
groups depth="3" prefix="":
    {{python}} script/cli.py groups --depth {{depth}} --prefix="{{prefix}}"

# Show regex impact, including every Descriptor and before/after text.
regex prefix="":
    {{python}} script/cli.py regex --prefix="{{prefix}}"

# Validate and merge a Descriptor,Text CSV batch into patch.csv.
apply batch:
    {{python}} script/cli.py apply "{{batch}}"
