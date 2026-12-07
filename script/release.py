"""Build and publish a versioned Better Trans release."""
import re
import subprocess

import build
from localization import read_json


VERSION = re.compile(r"v[0-9]+(?:\.[0-9]+)+")


def release(project, version):
    if not VERSION.fullmatch(version):
        raise ValueError("Release version must look like v<steam-build>.<translation-revision>, for example v26925037.1")
    expected_build = read_json(project.root / "upstream.lock").get("steam_build_id")
    if expected_build is None or not version.startswith(f"v{expected_build}."):
        raise ValueError(f"Release version must use the locked Steam build {expected_build}: v{expected_build}.<translation-revision>")
    result = build.build(project, version=version)
    archive = result["archive"]
    subprocess.run(
        [
            "gh", "release", "create", version, str(archive),
            "--title", f"Better Trans {version}",
            "--generate-notes",
        ],
        cwd=project.root,
        check=True,
    )
    print(f"GitHub release: {version}")
    print(f"Workshop package: {result['packages'][0]['target']}")
    return result
