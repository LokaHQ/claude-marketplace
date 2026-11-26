#!/usr/bin/env python3
"""
Turn projects.json, or the .json files from an export's projects zip, into one
rebuild checklist (Markdown).
Part of the Loka Claude Migration Toolkit. Brought to you by Loka, https://www.loka.com/
Not affiliated with or endorsed by Anthropic.

    python3 project_checklist.py projects.json [more project .json files] [--conversations conversations.json] [--out project-rebuild-checklist.md] [--only "Project name"]

For each project: name, description and instructions ready to paste, the
knowledge files to re-upload, and tick boxes in the guide's Stage 4, Step 4 order.
Reads only the files given. Needs Python 3.8 or newer.
"""

import argparse
import json
import os
import sys


def fence(text):
    text = text or ""
    ticks = "```"
    while ticks in text:
        ticks += "`"
    return f"{ticks}\n{text}\n{ticks}"


def checklist(projects, only=None, others=()):
    if only:
        projects = [p for p in projects if only.lower() in (p.get("name") or "").lower()]
    lines = ["# Project rebuild checklist", "",
             "Follow these in the new organization: **Projects → New project**. Paste each part into the matching field.",
             "Rebuild only the projects you created (listed below). A project someone else shared with you is rebuilt "
             "by its creator, or by the Primary Owner if the creator has left, who then shares it with you again. "
             "That way every project is rebuilt exactly once.", ""]
    for i, p in enumerate(projects, 1):
        docs = p.get("docs") or []
        lines += [f"## {i}. {(p.get('name') or 'Untitled').strip()}", ""]
        if "is_private" in p:
            lines += [f"Old sharing: {'private or shared with named people' if p['is_private'] else 'shared with the whole organization'}", ""]
        lines += ["- [ ] Paste the **name**:", "", fence((p.get("name") or "").strip()), ""]
        lines += ["- [ ] Paste the **description**" + (":" if p.get("description") else " (none in the old project, leave it blank)"), ""]
        if p.get("description"):
            lines += [fence(p["description"]), ""]
        lines += ["- [ ] Click **Create project**", ""]
        lines += ["- [ ] Paste the **instructions** and save" + (":" if p.get("prompt_template") else " (none in the old project)"), ""]
        if p.get("prompt_template"):
            lines += [fence(p["prompt_template"]), ""]
        if docs:
            lines += [f"- [ ] Upload the **knowledge files** ({len(docs)}). Use the originals you downloaded from the old "
                      "project, so formatting is kept. Your own export doesn't include the contents of files you "
                      "uploaded, so download them before your old account is removed:", ""]
            lines += [f"  - [ ] {d.get('filename') or 'untitled'}" for d in docs] + [""]
        else:
            lines += ["- No knowledge files in this export. If the old project had files, download them from the old project and upload them.", ""]
        lines += ["- [ ] Check name, description, instructions and files match the old project",
                  "- [ ] If others need it, click **Share** and add them", ""]
    if not projects:
        lines += ["No projects found" + (f" matching '{only}'." if only else "."), ""]
    if others:
        lines += ["## Shared with you: don't rebuild these", "",
                  "Their creator (or the Primary Owner) rebuilds them and shares them with you again. Wait for the new link.", ""]
        lines += [f"- {(p.get('name') or 'Untitled').strip()} (created by {(p.get('creator') or {}).get('full_name') or 'someone else'})" for p in others] + [""]
    lines += ["---", "", "Made with the Loka Claude Migration Toolkit. Brought to you by [Loka](https://www.loka.com/). "
              "Not affiliated with or endorsed by Anthropic. Verify each part against the old project."]
    return "\n".join(lines) + "\n", len(projects)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("projects_json", nargs="+")
    ap.add_argument("--out", default="project-rebuild-checklist.md")
    ap.add_argument("--only", help="Only projects whose name contains this text")
    ap.add_argument("--conversations", help="The person's conversations.json, used to tell their own projects from ones shared with them")
    a = ap.parse_args(argv)
    projects = []
    for path in a.projects_json:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        projects += [p for p in (data if isinstance(data, list) else [data])
                     if isinstance(p, dict) and ("prompt_template" in p or "docs" in p)]
    me = None
    if a.conversations:
        with open(a.conversations, encoding="utf-8") as f:
            convs = json.load(f)
        owners = {(c.get("account") or {}).get("uuid") for c in (convs if isinstance(convs, list) else [convs])
                  if isinstance(c, dict) and "chat_messages" in c} - {None, ""}
        if len(owners) > 1:
            raise SystemExit(f"That conversations file holds {len(owners)} people's chats. That's an organization export: the "
                             "Primary Owner opens it in the Claude Export Viewer and uses Save this person's files instead.")
        me = next(iter(owners), None)
    people = {(p.get("creator") or {}).get("uuid") for p in projects} - {None}
    if me is None and len(people) > 1:
        raise SystemExit(f"This file holds projects from {len(people)} people. If it's your own export, run again with "
                         "--conversations conversations.json so only your own projects are listed. If it's an organization "
                         "export, the Primary Owner opens it in the Claude Export Viewer and uses Save this person's files instead.")
    others = [p for p in projects if me and (p.get("creator") or {}).get("uuid") not in (None, me)]
    mine = [p for p in projects if p not in others]
    text, n = checklist(mine, a.only, others)
    os.umask(0o077)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"Wrote {a.out} with {n} project(s) to rebuild" + (f" and {len(others)} shared with you (rebuilt by their creator)." if others else "."))
    if not projects:
        print("No projects found. Is this the projects.json from a Claude export?", file=sys.stderr)


if __name__ == "__main__":
    main()
