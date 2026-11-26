#!/usr/bin/env python3
"""
Prepare an old chat to continue in the new organization (guide Stage 4, Step 5).
Part of the Loka Claude Migration Toolkit. Brought to you by Loka, https://www.loka.com/
Not affiliated with or endorsed by Anthropic.

    python3 continue_chat.py conversations.json --list [--search "pricing"]
    python3 continue_chat.py conversations.json --chat "Q3 pricing analysis"
    python3 continue_chat.py conversations.json --archive old-chats

--archive writes every chat as its own Markdown file into a folder (with an index),
ready to upload as knowledge files to one private "Old org archive" project in the
new organization, so Claude can search and quote old chats from there.

--list shows matching chats with their dates and ids. --chat (a name, part of a
name, or an id from --list) writes the chat as Markdown to continue-<chat name>.md,
with the opening line the guide recommends already at the top, ready to paste
into a new chat. Reads only the file given. Needs Python 3.8 or newer.
"""

import argparse
import json
import os
import re
import sys

OPENER = ("Below is a previous conversation I had with you in another workspace. Read it, "
          "give me a short summary of where we left off, and then wait for my next instruction.")


def title(c):
    return c.get("name") or "Untitled"


def msg_text(m):
    blocks = [b if isinstance(b, dict) else {"type": "text", "text": str(b)} for b in (m.get("content") or [])]
    parts = [b["text"] for b in blocks if b.get("type") == "text" and b.get("text")]
    return "\n\n".join(parts) or m.get("text") or ""


def attached(m):
    """Text of attached files, and the names of files that can't be pasted (images, PDFs)."""
    out = []
    for a in m.get("attachments") or []:
        out += [f"Attached file {a.get('file_name') or 'untitled'}:", "", a.get("extracted_content") or "", ""]
    for f in m.get("files") or []:
        out += [f"(File {f.get('file_name') or 'untitled'} isn't included. Upload it to the new chat if Claude needs it.)", ""]
    return out


def to_markdown(c):
    out = [OPENER, "", "---", "", f"# {title(c)}", ""]
    for m in c.get("chat_messages") or []:
        who = "You" if m.get("sender") == "human" else "Claude"
        out += [f"## {who} ({(m.get('created_at') or '')[:16].replace('T', ' ')} UTC)", "", msg_text(m), ""] + attached(m)
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("conversations_json")
    ap.add_argument("--list", action="store_true", help="List chats (newest first)")
    ap.add_argument("--search", help="Only chats whose name contains this text (with --list)")
    ap.add_argument("--chat", help="Name, part of the name, or id (from --list) of the chat to prepare")
    ap.add_argument("--out", help="Output file (default: continue-<chat name>.md)")
    ap.add_argument("--archive", metavar="FOLDER", help="Write every chat as its own Markdown file into this folder")
    a = ap.parse_args(argv)
    with open(a.conversations_json, encoding="utf-8") as f:
        data = json.load(f)
    chats = [c for c in (data if isinstance(data, list) else [data]) if isinstance(c, dict) and "chat_messages" in c]
    people = {(c.get("account") or {}).get("uuid") for c in chats} - {None}
    if len(people) > 1:
        raise SystemExit(f"This file holds {len(people)} people's chats. That's an organization export: the Primary Owner "
                         "opens it in the Claude Export Viewer and uses Save this person's files instead.")
    chats.sort(key=lambda c: c.get("updated_at") or c.get("created_at") or "", reverse=True)

    if a.archive:
        os.umask(0o077)  # private chats
        os.makedirs(a.archive, exist_ok=True)
        index, used = ["# Old chats", "", "One file per chat from the old organization, newest first.", ""], set()
        for c in chats:
            day = (c.get("created_at") or "")[:10]
            name = (day + " " + re.sub(r"[^\w.-]+", "_", title(c)).strip("._")[:60]).strip() or "chat"
            fname, k = name + ".md", 2
            while fname in used:
                fname, k = f"{name}-{k}.md", k + 1
            used.add(fname)
            body = to_markdown(c).split("---", 1)[1].lstrip()  # drop the 'continue' opener
            with open(os.path.join(a.archive, fname), "w", encoding="utf-8") as f:
                f.write(f"Old chat from the previous Claude organization, started {day}.\n\n" + body)
            index.append(f"- {day}: {title(c)} ({fname})")
        with open(os.path.join(a.archive, "00-index.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(index) + "\n")
        print(f"Wrote {len(chats)} chat file(s) and 00-index.md to {a.archive}. Upload them to one private project, "
              "for example \"Old org archive\", in the new organization.")
        return

    if a.list or not a.chat:
        q = (a.search or "").lower()
        hits = [c for c in chats if q in title(c).lower()]
        for c in hits[:50]:
            print(f"{(c.get('updated_at') or c.get('created_at') or '')[:10]}  {len(c.get('chat_messages') or []):>4} msgs  {c.get('uuid')}  {title(c)}")
        print(f"{len(hits)} chat(s)" + (" (showing 50)" if len(hits) > 50 else ""))
        return

    q = a.chat.lower()
    exact = [c for c in chats if (c.get("uuid") or "").lower() == q] or [c for c in chats if title(c).lower() == q]
    hits = exact or [c for c in chats if q in title(c).lower()]
    if not hits:
        raise SystemExit(f"No chat named like '{a.chat}'. Use --list to see the names.")
    if len(hits) > 1:
        print("Several chats match. Using the most recent; pass an id to pick another:", file=sys.stderr)
        for c in hits[:10]:
            print(f"  {(c.get('updated_at') or '')[:10]}  {c.get('uuid')}  {title(c)}", file=sys.stderr)
    md = to_markdown(hits[0])
    out = a.out or "continue-" + (re.sub(r"[^\w.-]+", "_", title(hits[0])).strip("._")[:60] or "chat") + ".md"
    os.umask(0o077)  # the file holds a private chat
    with open(out, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"Wrote {out}: '{title(hits[0])}', {len(hits[0].get('chat_messages') or [])} messages, {len(md):,} characters.")
    if len(md) > 400_000:
        print("This chat is very long. Paste only the most recent part, or the new chat may not fit it.", file=sys.stderr)


if __name__ == "__main__":
    main()
