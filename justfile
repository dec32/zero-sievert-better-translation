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

# Install both local copies. Add -r or --real-gun-names to use real weapon names.
install *options:
    {{python}} script/cli.py install {{options}}

# Remove BetterTrans from both local mod directories without rebuilding.
uninstall:
    {{python}} script/cli.py uninstall

# Publish to github (default) or steam (content-only via Steamworks).
release target="github":
    {{python}} script/cli.py release "{{target}}"

# Synchronize all Steam page titles, descriptions and tags from the TOML source.
push-meta:
    {{python}} script/cli.py push-meta


################################################################################
# Import official data and build lock; preserve all work and patch files.
sync build_id="":
    {{python}} script/cli.py sync {{if build_id != "" { "--build-id " + build_id } else { "" }}}

# Show counts without running checks or writing reports.
status:
    {{python}} script/cli.py status

# Generate or resume a complete worksheet; --refresh rebuilds it from saved patches.
work lang="" *options:
    {{python}} script/cli.py work "{{lang}}" {{options}}

# Check a worksheet without modifying translations or saved patches.
check lang="":
    {{python}} script/cli.py check "{{lang}}"

# Confirm the complete worksheet and generate clean fix/fill diffs.
patch lang="":
    {{python}} script/cli.py patch "{{lang}}"
