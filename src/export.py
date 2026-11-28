#!/usr/bin/env python3
"""Export the brand assets from Figma into data/, and commit them.

Every export setting on every variant of every component set in the Figma file
becomes one file:

    data/<component set>/<variant>/<component set><suffix>.<format>

The names are the Figma layers' own, unchanged, such as
`data/Logo Vector/Mode=Dark/Logo Vector.svg`. A `/` in one would add a folder
level, so it fails the run. Export settings anywhere else (on a component set,
or on a layer inside a variant) are listed in the run's summary and not
exported. data/ mirrors the file: an export that no longer exists is deleted.

Under GitHub Actions the changes are committed to the branch the workflow runs
on with GraphQL's createCommitOnBranch, as regulad/homelab's tasks/exports.sh
does. GitHub signs that commit, and refuses it if the branch moved since the
checkout. Run anywhere else, it writes the changes into data/ and commits
nothing.

Environment: FIGMA_FILE_KEY, FIGMA_TOKEN (a token with file_content:read), and
under Actions GITHUB_TOKEN with contents: write. AGENTS.md has the limits.
"""

import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

FIGMA_API = "https://api.figma.com/v1"
DATA = Path("data")
# Figma's export formats, as the REST API names them, and their extensions.
EXTENSIONS = {"SVG": "svg", "PNG": "png", "JPG": "jpg", "PDF": "pdf"}


def fetch(url, headers=None, body=None):
    request = urllib.request.Request(url, data=body, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        # Figma explains a 429 in Retry-After and its X-Figma-* headers.
        hints = {
            name: value
            for name, value in error.headers.items()
            if name.lower() == "retry-after" or name.lower().startswith("x-figma-")
        }
        detail = error.read()[:1000].decode(errors="replace")
        path = urllib.parse.urlsplit(url).path
        sys.exit(f"{error.code} {error.reason} from {path}: {detail} {hints or ''}")


def figma(path, **params):
    url = f"{FIGMA_API}/{path}?{urllib.parse.urlencode(params)}"
    return json.loads(fetch(url, {"X-Figma-Token": os.environ["FIGMA_TOKEN"]}))


def walk(node, parent=None):
    yield node, parent
    for child in node.get("children", []):
        yield from walk(child, node)


def scale(node, setting):
    constraint = setting.get("constraint") or {"type": "SCALE", "value": 1}
    if constraint["type"] == "SCALE":
        return constraint["value"]
    box = node["absoluteBoundingBox"]
    return (
        constraint["value"]
        / box["width" if constraint["type"] == "WIDTH" else "height"]
    )


def plan(document):
    """The exports, as (path, variant, setting), and the export settings left out."""
    exports, ignored = [], []
    for node, parent in walk(document):
        settings = node.get("exportSettings") or []
        if not settings:
            continue
        if (
            node["type"] != "COMPONENT"
            or parent is None
            or parent["type"] != "COMPONENT_SET"
        ):
            ignored.append(node)
            continue
        for setting in settings:
            names = (parent["name"], node["name"], setting["suffix"])
            if any("/" in name for name in names):
                sys.exit(
                    f"A '/' in {names} would add a folder level under data/: rename it in Figma."
                )
            if setting["format"] not in EXTENSIONS:
                sys.exit(
                    f"{node['name']} in {parent['name']} exports as {setting['format']}, which this can't name."
                )
            name = (
                f"{parent['name']}{setting['suffix']}.{EXTENSIONS[setting['format']]}"
            )
            exports.append((DATA / parent["name"] / node["name"] / name, node, setting))
    paths = [path for path, _, _ in exports]
    if len(set(paths)) != len(paths):
        sys.exit(
            f"Two exports share a path: {sorted({str(p) for p in paths if paths.count(p) > 1})}"
        )
    return exports, ignored


def render(key, exports):
    """Each export's contents, rendered once per format and scale."""
    groups = {}
    for _, node, setting in exports:
        groups.setdefault((setting["format"].lower(), scale(node, setting)), set()).add(
            node["id"]
        )
    urls = {}
    for (fmt, factor), ids in groups.items():
        images = figma(
            f"images/{key}", ids=",".join(sorted(ids)), format=fmt, scale=factor
        )
        if images.get("err"):
            sys.exit(f"Figma couldn't render {sorted(ids)} as {fmt}: {images['err']}")
        for node_id, url in images["images"].items():
            if not url:
                sys.exit(f"Figma rendered nothing for {node_id} as {fmt}.")
            urls[fmt, factor, node_id] = url
    contents = {}
    for path, node, setting in exports:
        url = urls[setting["format"].lower(), scale(node, setting), node["id"]]
        contents[path.as_posix()] = fetch(url)
    return contents


def commit(headline, body, additions, deletions):
    query = "mutation($input: CreateCommitOnBranchInput!) { createCommitOnBranch(input: $input) { commit { url } } }"
    changes = {
        "additions": [
            {"path": path, "contents": base64.b64encode(data).decode()}
            for path, data in additions.items()
        ],
        "deletions": [{"path": path} for path in deletions],
    }
    variables = {
        "input": {
            "branch": {
                "repositoryNameWithOwner": os.environ["GITHUB_REPOSITORY"],
                "branchName": os.environ["GITHUB_REF_NAME"],
            },
            "expectedHeadOid": os.environ["GITHUB_SHA"],
            "message": {"headline": headline, "body": body},
            "fileChanges": changes,
        }
    }
    response = json.loads(
        fetch(
            os.environ.get("GITHUB_GRAPHQL_URL", "https://api.github.com/graphql"),
            {
                "Authorization": f"bearer {os.environ['GITHUB_TOKEN']}",
                "Content-Type": "application/json",
            },
            json.dumps({"query": query, "variables": variables}).encode(),
        )
    )
    if response.get("errors"):
        sys.exit(f"createCommitOnBranch failed: {json.dumps(response['errors'])}")
    return response["data"]["createCommitOnBranch"]["commit"]["url"]


def main():
    key = os.environ["FIGMA_FILE_KEY"]
    file = figma(f"files/{key}")
    exports, ignored = plan(file["document"])
    contents = render(key, exports)

    existing = {path.as_posix() for path in DATA.rglob("*") if path.is_file()}
    additions = {
        path: data
        for path, data in contents.items()
        if not Path(path).is_file() or Path(path).read_bytes() != data
    }
    deletions = sorted(existing - contents.keys())

    summary = [
        f"Figma file {file['name']}, version {file['version']}, last modified {file['lastModified']}.",
        "",
    ]
    summary += [
        f"- `{path}`" + (" (new or changed)" if path in additions else "")
        for path in sorted(contents)
    ]
    summary += [f"- `{path}` (deleted)" for path in deletions]
    if ignored:
        summary += ["", "Export settings outside variants, not exported:", ""]
        summary += [
            f"- {node['name']} ({node['type']}, {node['id']})" for node in ignored
        ]

    if not additions and not deletions:
        summary += ["", "data/ already matches the file: nothing to commit."]
    elif os.environ.get("GITHUB_ACTIONS") == "true":
        changed = sorted([*additions, *deletions])
        body = f"From {file['name']} ({key}), last modified {file['lastModified']}:\n\n"
        body += "\n".join(f"- {path}" for path in changed)
        url = commit(
            f"chore(data): export Figma version {file['version']}",
            body,
            additions,
            deletions,
        )
        summary += ["", f"Committed {url}"]
    else:
        for path, data in additions.items():
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            Path(path).write_bytes(data)
        for path in deletions:
            Path(path).unlink()
        summary += ["", "Written into data/, not committed."]

    text = "\n".join(summary) + "\n"
    print(text)
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as handle:
            handle.write(text)


if __name__ == "__main__":
    main()
