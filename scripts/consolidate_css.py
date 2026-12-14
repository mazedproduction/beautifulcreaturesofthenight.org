#!/usr/bin/env python3
"""One-time lossless BCOTN CSS consolidation.

Reads the existing local stylesheet links on every real page, concatenates their
CSS in original cascade order, and replaces those links with one fingerprinted
bundle. External font links, inline styles, JS, images, HTML copy and layout stay
untouched. Original CSS sources remain in Git for safe rollback.
"""
from __future__ import annotations

import hashlib
import pathlib
import re
import sys
from urllib.parse import urlsplit

ROOT = pathlib.Path(__file__).resolve().parents[1]
LINK = re.compile(r'<link\b[^>]*>', re.IGNORECASE | re.DOTALL)
ATTR = re.compile(r'([\w:-]+)\s*=\s*(["\'])(.*?)\2', re.DOTALL)
IMPORT = re.compile(r'(?m)^\s*@import\s+', re.IGNORECASE)
CHARSET = re.compile(r'(?m)^\s*@charset\s+["\'][^"\']+["\']\s*;', re.IGNORECASE)
CSS_URL = re.compile(r'url\(\s*(["\']?)(.*?)\1\s*\)', re.IGNORECASE | re.DOTALL)


def attrs(tag: str) -> dict[str, str]:
    return {match.group(1).lower(): match.group(3) for match in ATTR.finditer(tag)}


def bundle_page(page: pathlib.Path) -> tuple[bool, int, str]:
    html = page.read_text(encoding="utf-8")
    local = []
    for match in LINK.finditer(html):
        options = attrs(match.group())
        if "stylesheet" not in options.get("rel", "").lower().split():
            continue
        href = options.get("href", "")
        if not href.startswith("/") or not urlsplit(href).path.endswith(".css"):
            continue
        if options.get("media", "all") not in ("all", ""):
            raise ValueError(f"{page}: stylesheet media must be audited: {href}")
        if options.get("integrity") or options.get("disabled"):
            raise ValueError(f"{page}: protected stylesheet link: {href}")
        local.append((match.start(), match.end(), urlsplit(href).path.lstrip("/")))

    if not local:
        return False, 0, "already bundled or no local CSS"

    pieces = []
    ordered = []
    for _, _, path in local:
        source_path = ROOT / path
        if not source_path.is_file():
            raise FileNotFoundError(f"{page}: {path}")
        content = source_path.read_text(encoding="utf-8")
        if IMPORT.search(content):
            raise ValueError(f"CSS @import needs manual review: {path}")
        if CHARSET.search(content):
            content = CHARSET.sub("", content)
        # Existing CSS is at site root. The compiled CSS must also stay in root,
        # so document-relative asset URLs retain their original resolution.
        if len(pathlib.PurePosixPath(path).parts) != 1:
            raise ValueError(f"CSS must be root-level to preserve url(): {path}")
        # Preserve *all* declarations and their order. Boundaries prevent tokens
        # and terminal comments from swallowing the next original file.
        pieces.append(f"\n/* ===== Original stylesheet: {path} ===== */\n{content}\n")
        ordered.append(path)
    compiled = "".join(pieces)
    digest = hashlib.sha256(compiled.encode("utf-8")).hexdigest()[:14]
    name = f"bcotn-compiled-{digest}.css"
    destination = ROOT / name
    if destination.exists() and destination.read_text(encoding="utf-8") != compiled:
        raise ValueError(f"Existing bundle mismatch: {destination}")
    destination.write_text(compiled, encoding="utf-8")

    # Reverse-order replacement makes HTML unaffected outside the original links.
    # Place replacement at the *first* existing local CSS link, after any font links.
    new_link = f'<link rel="stylesheet" href="/{name}">'
    result = html
    for start, end, _ in reversed(local):
        result = result[:start] + (new_link if start == local[0][0] else "") + result[end:]
    if result.count(new_link) != 1:
        raise AssertionError(f"{page}: expected exactly one compiled link")
    page.write_text(result, encoding="utf-8")
    return True, len(local), name


def main() -> None:
    pages = sorted(
        p for p in ROOT.rglob("index.html")
        if not any(x.startswith(".") or x in ("node_modules", "_site", "dist", "vendor") for x in p.relative_to(ROOT).parts)
    )
    if not pages:
        raise SystemExit("No pages found")
    changed = 0
    for page in pages:
        updated, count, bundle = bundle_page(page)
        if updated:
            changed += 1
        print(f"{page.relative_to(ROOT)}: {count} local stylesheets → {bundle}")
    print(f"Finished: {changed}/{len(pages)} pages consolidated; original stylesheets kept.")
    if changed == 0:
        print("No changes needed; idempotent.")


if __name__ == "__main__":
    main()
