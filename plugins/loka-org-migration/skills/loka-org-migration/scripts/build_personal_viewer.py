#!/usr/bin/env python3
"""
Loka Claude Migration Toolkit: build a personal viewer
======================================================
Part of the Loka Claude Migration Toolkit. Brought to you by Loka, https://www.loka.com/
Not affiliated with or endorsed by Anthropic.

Copies the Claude Export Viewer with someone's export already inside it, so
they open one file and their chats, projects and artifacts are there. Nothing to load.

    python3 build_personal_viewer.py conversations.json projects.json [users.json] \
        --out my-claude-archive.html

Accepts any mix of conversations.json, projects.json and users.json from a
Claude data export, the export_<email>.json file saved by the viewer, or the
for-the-viewer folder made by the Compliance API pull (which adds artifacts.json).
The data is copied into the HTML file as-is. Nothing is sent anywhere, and the
result is private: it holds the person's chats.

Needs Python 3.8 or newer and nothing else.
"""

import argparse
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_CANDIDATES = [
    os.path.join(HERE, "..", "loka-claude-export-viewer.html"),
    os.path.join(HERE, "loka-claude-export-viewer.html"),
    os.path.join(HERE, "..", "assets", "loka-claude-export-viewer.html"),
]
MARKER = "const PRELOAD = null; /*__PRELOAD__*/"


def classify(items):
    """Sort the objects in an export file into conversations, projects, artifacts and users."""
    out = {"conversations": [], "projects": [], "artifacts": [], "users": []}
    for o in items if isinstance(items, list) else [items]:
        if not isinstance(o, dict) or not o.get("uuid"):
            continue
        if o.get("object") == "artifact":
            out["artifacts"].append(o)
        elif isinstance(o.get("chat_messages"), list):
            out["conversations"].append(o)
        elif "prompt_template" in o or ("docs" in o and "name" in o):
            out["projects"].append(o)
        elif o.get("uuid") and ("email_address" in o or "full_name" in o):
            out["users"].append(o)
    return out


def build(paths, out_path, template=None, label=None):
    template = template or next((p for p in TEMPLATE_CANDIDATES if os.path.exists(p)), None)
    if not template:
        raise SystemExit("Can't find loka-claude-export-viewer.html. Pass --template.")
    with open(template, encoding="utf-8") as f:
        html = f.read()
    if MARKER not in html:
        raise SystemExit("This viewer file has no data slot (PRELOAD marker). Use the toolkit's viewer.")

    data = {"conversations": [], "projects": [], "artifacts": [], "users": []}
    files = []
    for p in paths:
        if os.path.isdir(p):
            files += [os.path.join(p, n) for n in sorted(os.listdir(p)) if n.endswith(".json")]
        else:
            files.append(p)
    for p in files:
        try:
            with open(p, encoding="utf-8") as f:
                part = classify(json.load(f))
        except (OSError, ValueError) as e:
            raise SystemExit(f"Can't read {p}: {e}")
        if not any(part.values()):
            raise SystemExit(f"{p} isn't a conversations, projects, artifacts or users file from a Claude export.")
        for k in data:
            seen = {o.get("uuid") for o in data[k]}
            data[k] += [o for o in part[k] if o.get("uuid") not in seen]

    people = {(c.get("account") or {}).get("uuid") for c in data["conversations"] + data["artifacts"]} - {None, ""}
    people |= {u["uuid"] for u in data["users"]}
    if len(people) > 1:
        raise SystemExit(f"These files hold {len(people)} people's data. That's an organization export: open it in the "
                         "Claude Export Viewer and use Save this person's files instead.")

    data["label"] = label or ", ".join(os.path.basename(p) for p in files)
    # Embed safely inside a <script> block: no "<" at all, so "</script>" and "<!--" can't end it early.
    blob = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    html = html.replace(MARKER, f"const PRELOAD = {blob}; /*__PRELOADED__*/", 1)
    html = html.replace("<title>Claude Export Viewer</title>", "<title>My Claude archive</title>", 1)

    os.umask(0o077)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    return {k: len(v) for k, v in data.items() if k != "label"}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build a Claude Export Viewer with an export already inside it.")
    ap.add_argument("inputs", nargs="+", help="conversations.json, projects.json, artifacts.json, users.json, or a folder holding them")
    ap.add_argument("--out", default="my-claude-archive.html", help="Output HTML file (default: my-claude-archive.html)")
    ap.add_argument("--template", help="Path to loka-claude-export-viewer.html, if it isn't next to this script")
    ap.add_argument("--label", help="Text shown as the data source in the viewer")
    a = ap.parse_args(argv)
    counts = build(a.inputs, a.out, a.template, a.label)
    print(f"Built {a.out}: {counts['conversations']} conversation(s), {counts['projects']} project(s), "
          f"{counts['artifacts']} artifact(s), {counts['users']} user name(s).")
    print("This file holds private chats. Keep it to yourself.")


if __name__ == "__main__":
    main()
