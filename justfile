set dotenv-load := true
set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-Command"]
set shell := ["sh", "-cu"]

python := if os() == "windows" { "python" } else { "python3" }

default:
    @just --list

################################################################################

# Validate all maintained translations and build the release tree and ZIP.
build:
    {{python}} script/cli.py build

# Rebuild and install the combined Better Trans mod.
install:
    {{python}} script/cli.py install

# Publish to github (default) or steam (content-only via Steamworks).
release target="github":
    {{python}} script/cli.py release "{{target}}"

# Synchronize all Steam page titles, descriptions and tags from the YAML source.
push-meta:
    {{python}} script/cli.py push-meta


################################################################################
# Sync official data and translation inputs; rejects older Steam builds.
sync build_id="":
    {{python}} script/cli.py sync {{if build_id != "" { "--build-id " + build_id } else { "" }}}

# Show counts without running checks or writing reports.
status:
    {{python}} script/cli.py status

# Check final text and write validation reports.
check:
    {{python}} script/cli.py check

# Export missing translations with English source, optionally filtered by Descriptor prefix.
next limit="20" prefix="":
    {{python}} script/cli.py next --limit {{limit}} --prefix="{{prefix}}"

# Count missing translations by Descriptor depth, optionally filtered by prefix.
groups depth="3" prefix="":
    {{python}} script/cli.py groups --depth {{depth}} --prefix="{{prefix}}"

# Validate a Descriptor,Text batch and route to fix.csv or fill.csv by official text.
apply batch:
    {{python}} script/cli.py apply "{{batch}}"

# Show persistent review progress, grouped by Descriptor.
review-status prefix="" depth="2":
    {{python}} script/cli.py review status --prefix="{{prefix}}" --depth {{depth}}

# Export a review batch; pending includes text changed since its last review.
review limit="30" prefix="" state="pending":
    {{python}} script/cli.py review next --limit {{limit}} --prefix="{{prefix}}" --state {{state}}

# Save sorted review decisions; accepted forbids Note, fixed/deferred require Note.
review-record batch:
    {{python}} script/cli.py review record "{{batch}}"
