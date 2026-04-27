#!/usr/bin/env python3
import json
import os
import re
from datetime import datetime, timezone

INPUT = "/root/.claude/uploads/d5e1aa65-f08e-4878-b692-1f818068bd78/019dcfc5-conversations.json"
OUTPUT_DIR = "/home/user/Claude-code-/chat_archive"


def slugify(text):
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text)
    text = re.sub(r"-+", "-", text)
    return text[:60].strip("-")


def parse_date(iso_str):
    return datetime.fromisoformat(iso_str.replace("Z", "+00:00"))


def render_content_block(block):
    btype = block.get("type")
    if btype == "text":
        return block.get("text", "").strip()
    if btype == "tool_use":
        name = block.get("name", "unknown_tool")
        inp = block.get("input", {})
        msg = block.get("message", "")
        lines = [f"**[Tool call: {name}]**"]
        if msg:
            lines.append(f"_{msg}_")
        if inp:
            lines.append("```json")
            lines.append(json.dumps(inp, indent=2))
            lines.append("```")
        return "\n".join(lines)
    if btype == "tool_result":
        content = block.get("content", "")
        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    parts.append(item.get("text", ""))
                else:
                    parts.append(str(item))
            content = "\n".join(parts)
        lines = ["**[Tool result]**", "```", str(content)[:2000], "```"]
        return "\n".join(lines)
    return f"**[{btype} block]**"


def render_message(msg):
    sender = msg.get("sender", "unknown")
    label = "**Human**" if sender == "human" else "**Assistant**"

    parts = []

    # Prefer content blocks when available; fall back to top-level text
    content_blocks = msg.get("content", [])
    if content_blocks:
        for block in content_blocks:
            rendered = render_content_block(block)
            if rendered:
                parts.append(rendered)
    else:
        text = msg.get("text", "").strip()
        if text:
            parts.append(text)

    # Attachments
    for att in msg.get("attachments", []):
        fname = att.get("file_name") or att.get("name") or "attachment"
        ftype = att.get("file_type") or ""
        size = att.get("file_size") or ""
        parts.append(f"_[Attachment: {fname}{' (' + ftype + ')' if ftype else ''}{' ' + str(size) + ' bytes' if size else ''}]_")

    # Files
    for f in msg.get("files", []):
        fname = f.get("file_name") or f.get("name") or "file"
        parts.append(f"_[File: {fname}]_")

    body = "\n\n".join(parts) if parts else "_[empty message]_"
    ts = msg.get("created_at", "")
    ts_str = f" _{parse_date(ts).strftime('%H:%M:%S UTC')}_" if ts else ""

    return f"{label}{ts_str}\n\n{body}"


def conversation_to_markdown(conv):
    title = conv.get("name") or "Untitled"
    summary = conv.get("summary") or ""
    created = conv.get("created_at", "")
    updated = conv.get("updated_at", "")
    uuid = conv.get("uuid", "")

    date_str = parse_date(created).strftime("%Y-%m-%d") if created else "0000-00-00"
    created_display = parse_date(created).strftime("%Y-%m-%d %H:%M UTC") if created else ""
    updated_display = parse_date(updated).strftime("%Y-%m-%d %H:%M UTC") if updated else ""

    lines = [
        f"# {title}",
        "",
        f"**Date:** {created_display}  ",
        f"**Last updated:** {updated_display}  ",
        f"**UUID:** {uuid}  ",
    ]
    if summary:
        lines += ["", f"**Summary:** {summary}", ""]
    lines += ["", "---", ""]

    messages = conv.get("chat_messages", [])
    for i, msg in enumerate(messages):
        lines.append(render_message(msg))
        if i < len(messages) - 1:
            lines.append("\n---\n")

    return date_str, title, "\n".join(lines)


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    with open(INPUT, "r", encoding="utf-8") as f:
        data = json.load(f)

    filename_counts = {}
    written = []

    for conv in data:
        date_str, title, markdown = conversation_to_markdown(conv)
        slug = slugify(title) or "untitled"
        base_name = f"{date_str}-{slug}"

        # Handle duplicate filenames
        count = filename_counts.get(base_name, 0)
        filename_counts[base_name] = count + 1
        if count > 0:
            base_name = f"{base_name}-{count}"

        out_path = os.path.join(OUTPUT_DIR, f"{base_name}.md")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(markdown)
        written.append(out_path)
        print(f"Written: {os.path.basename(out_path)}")

    print(f"\nDone. {len(written)} files written to {OUTPUT_DIR}/")


if __name__ == "__main__":
    main()
