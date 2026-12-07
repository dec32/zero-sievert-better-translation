"""Publish BetterTrans to GitHub or update Workshop content without page edits."""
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


def release_workshop(project):
    from steam_metadata import SteamClient, load_config

    config = load_config(project.root)
    item = int(config["workshop_id"])
    result = build.build(project)
    with SteamClient(project) as client:
        remote = client.query(item, "english")
        if remote["owner"] != client.owner:
            raise ValueError("The signed-in Steam account does not own this Workshop item")
        print(f"Updating Workshop item {item} (content only via Steamworks)", flush=True)
        client.update(item, content=result["packages"][0]["target"], change_note=NIGHTLY)
    print(f"Workshop release: https://steamcommunity.com/sharedfiles/filedetails/?id={item}")
    return {**result, "workshop_id": str(item), "workshop_uploaded": True}


def release(project, target="github"):
    if target == "steam":
        return release_workshop(project)
    if target != "github":
        raise ValueError(f"Unknown release target: {target}")
    result = build.build(project)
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
