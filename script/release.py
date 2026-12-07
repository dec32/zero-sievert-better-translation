"""Build and publish the rolling nightly Better Trans release."""
import subprocess

import build


NIGHTLY = "nightly"


def remove_existing_nightly(project):
    """Remove the local and remote objects used by the rolling nightly release."""
    subprocess.run(
        ["gh", "release", "delete", NIGHTLY, "--yes"],
        cwd=project.root,
        check=False,
    )
    subprocess.run(
        ["git", "tag", "-d", NIGHTLY],
        cwd=project.root,
        check=False,
    )
    subprocess.run(
        ["git", "push", "--delete", "origin", NIGHTLY],
        cwd=project.root,
        check=False,
    )


def release(project):
    result = build.build(project, version=NIGHTLY)
    remove_existing_nightly(project)
    subprocess.run(
        [
            "gh", "release", "create", NIGHTLY, str(result["archive"]),
            "--title", "Nightly Build",
            "--notes", "Nightly build from the current repository state.",
        ],
        cwd=project.root,
        check=True,
    )
    print(f"GitHub release: {NIGHTLY}")
    print(f"Workshop package: {result['packages'][0]['target']}")
    return result
