#!/usr/bin/env python3
"""Submit changed sitemap URLs to IndexNow (Bing and other participating engines).

By default this submits only URLs whose built files in dist/ changed (or are new)
since the last successful submission or seed. If nothing changed, it submits nothing.

Usage:
  SITE_URL=https://trytooldrop.com python3 submit_indexnow.py
  SITE_URL=https://trytooldrop.com python3 submit_indexnow.py --dry-run
  SITE_URL=https://trytooldrop.com python3 submit_indexnow.py --seed
  SITE_URL=https://trytooldrop.com python3 submit_indexnow.py --urls URL [URL ...]
  SITE_URL=https://trytooldrop.com python3 submit_indexnow.py --all

The content-hash manifest is stored in indexnow-state/manifest.json (next to this
script, not under dist/). That directory is local state and should not be committed.
Do not print the IndexNow key or its filename.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = os.environ.get("SITE_URL", "https://trytooldrop.com").rstrip("/")
HOST = SITE.split("://", 1)[-1]
DEFAULT_MANIFEST = ROOT / "indexnow-state" / "manifest.json"
DEFAULT_DIST = ROOT / "dist"
DEFAULT_CAP = 100

# Build-time timestamps that should not, by themselves, trigger a resubmit.
ISO_DT = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?"
)
BUILD_COMMENT = re.compile(
    r"<!--\s*(?:built|generated|build time|timestamp)[^>]*-->",
    re.I,
)


def find_key() -> tuple[str, Path]:
    keys = [
        p
        for p in (ROOT / "static").glob("*.txt")
        if re.fullmatch(r"[0-9a-fA-F]{8,128}", p.stem)
    ]
    if not keys:
        sys.exit("No IndexNow key file found in static/ (expected an 8–128 hex .txt file)")
    if len(keys) > 1:
        sys.exit("Multiple IndexNow key files in static/; keep exactly one 8–128 hex .txt file")
    return keys[0].stem, keys[0]


def sitemap_urls(dist: Path) -> list[str]:
    local = dist / "sitemap.xml"
    if local.is_file():
        raw = local.read_text(encoding="utf-8")
    else:
        with urllib.request.urlopen(f"{SITE}/sitemap.xml", timeout=30) as resp:
            raw = resp.read().decode("utf-8")
    root = ET.fromstring(raw)
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = [el.text.strip() for el in root.findall("sm:url/sm:loc", ns) if el.text]
    if not locs:
        locs = [
            el.text.strip()
            for el in root.findall(
                "{http://www.sitemaps.org/schemas/sitemap/0.9}url/{http://www.sitemaps.org/schemas/sitemap/0.9}loc"
            )
            if el.text
        ]
    if not locs:
        sys.exit("No <loc> entries found in sitemap")
    return locs


def normalize_content(text: str) -> str:
    text = ISO_DT.sub("TIMESTAMP", text)
    text = BUILD_COMMENT.sub("<!-- TIMESTAMP -->", text)
    return text


def content_hash(path: Path) -> str | None:
    if not path.is_file():
        return None
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return hashlib.sha256(raw).hexdigest()
    return hashlib.sha256(normalize_content(text).encode("utf-8")).hexdigest()


def url_to_dist_path(url: str, dist: Path) -> Path:
    if url == SITE or url == SITE + "/":
        rel = "/"
    elif url.startswith(SITE + "/"):
        rel = url[len(SITE):]
    else:
        # Allow a site-relative path.
        rel = url if url.startswith("/") else "/" + url
    rel = rel.split("?", 1)[0]
    if rel.endswith("/"):
        return dist / rel.lstrip("/") / "index.html"
    return dist / rel.lstrip("/")


def current_hashes(urls: list[str], dist: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    missing = []
    for url in urls:
        digest = content_hash(url_to_dist_path(url, dist))
        if digest is None:
            missing.append(url)
            continue
        out[url] = digest
    if missing:
        print(f"Warning: {len(missing)} sitemap URL(s) have no file in dist and were skipped:", file=sys.stderr)
        for url in missing[:10]:
            print(f"  {url}", file=sys.stderr)
        if len(missing) > 10:
            print(f"  ... and {len(missing) - 10} more", file=sys.stderr)
    return out


def load_manifest(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        sys.exit(f"Manifest is not valid JSON: {path} ({exc})")
    urls = data.get("urls")
    if not isinstance(urls, dict):
        sys.exit(f"Manifest is missing an 'urls' object: {path}")
    return {str(k): str(v) for k, v in urls.items()}


def save_manifest(path: Path, urls: dict[str, str], note: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "site": SITE,
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "note": note,
        "count": len(urls),
        "urls": urls,
    }
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def changed_urls(current: dict[str, str], previous: dict[str, str], sitemap: list[str]) -> list[str]:
    changed = []
    for url in sitemap:
        if url not in current:
            continue
        if previous.get(url) != current[url]:
            changed.append(url)
    return changed


def apply_cap(urls: list[str], cap: int, label: str) -> list[str]:
    if cap is not None and cap >= 0 and len(urls) > cap:
        print(
            f"Warning: {label} selected {len(urls)} URLs; submitting the first {cap} "
            f"(sitemap order). Re-run after this batch, or use --all for a full submit.",
            file=sys.stderr,
        )
        return urls[:cap]
    return urls


def post_indexnow(urls: list[str]) -> None:
    if not urls:
        print("IndexNow: nothing to submit")
        return
    key, _key_path = find_key()
    payload = {
        "host": HOST,
        "key": key,
        "keyLocation": f"{SITE}/{key}.txt",
        "urlList": urls,
    }
    req = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            print(f"IndexNow {resp.status}: submitted {len(urls)} URL(s)")
            if body:
                print(body)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        sys.exit(f"IndexNow HTTP {exc.code}: {detail or exc.reason}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Submit changed ToolDrop URLs to IndexNow")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument(
        "--all",
        action="store_true",
        help="Submit every sitemap URL (rare; prints a warning). Ignores the change cap.",
    )
    mode.add_argument(
        "--urls",
        nargs="+",
        metavar="URL",
        help="Submit this explicit list only",
    )
    mode.add_argument(
        "--seed",
        action="store_true",
        help="Record hashes for the current dist without submitting anything",
    )
    p.add_argument("--dry-run", action="store_true", help="Show what would be submitted, and do not POST or write the manifest")
    p.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST, help=f"Manifest path (default: {DEFAULT_MANIFEST})")
    p.add_argument("--dist", type=Path, default=DEFAULT_DIST, help=f"Built site directory (default: {DEFAULT_DIST})")
    p.add_argument("--cap", type=int, default=DEFAULT_CAP, help=f"Max URLs for a normal incremental run (default: {DEFAULT_CAP})")
    p.add_argument("--note", default="", help="Optional note stored in the manifest (used by --seed)")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    dist = args.dist
    manifest_path = args.manifest
    sitemap = sitemap_urls(dist)
    current = current_hashes(sitemap, dist)
    previous = load_manifest(manifest_path)

    if args.seed:
        if args.dry_run:
            print(f"IndexNow seed (dry run): would record {len(current)} URL(s) and submit 0")
            return
        save_manifest(
            manifest_path,
            current,
            args.note or "seeded from current dist without submitting",
        )
        print(f"IndexNow seed: recorded {len(current)} URL(s) in the manifest; submitted 0")
        return

    if args.urls:
        selected = []
        missing = []
        for raw in args.urls:
            url = raw.strip()
            if url.startswith("/"):
                url = SITE + url
            digest = current.get(url) or content_hash(url_to_dist_path(url, dist))
            if digest is None:
                missing.append(url)
            else:
                current[url] = digest
                selected.append(url)
        if missing:
            sys.exit("These --urls are not in dist: " + ", ".join(missing))
        label = "--urls"
        cap = None
    elif args.all:
        print(
            "Warning: --all submits the entire sitemap. Use this rarely; "
            "Bing has asked us to avoid IndexNow batch mode after large full-sitemap submits.",
            file=sys.stderr,
        )
        selected = [u for u in sitemap if u in current]
        label = "--all"
        cap = None
    else:
        if not previous:
            print(
                "Warning: no IndexNow manifest found, so a default run would look like a full "
                f"sitemap submit ({len(current)} URLs). Seed the manifest first with --seed, "
                "or pass --all if you really want a full submit.",
                file=sys.stderr,
            )
            sys.exit("Refusing to submit everything by default. Run --seed or --all.")
        selected = changed_urls(current, previous, sitemap)
        label = "incremental"
        cap = args.cap

    if cap is not None:
        selected = apply_cap(selected, cap, label)

    if args.dry_run:
        print(f"IndexNow dry run: would submit {len(selected)} URL(s)")
        for url in selected:
            print(url)
        return

    if not selected:
        print("IndexNow: nothing to submit")
        return

    post_indexnow(selected)

    # Only record hashes for URLs that were actually submitted, plus
    # unchanged URLs already in the previous manifest, and drop removed ones.
    if args.all:
        updated = dict(current)
    else:
        updated = {u: previous[u] for u in previous if u in current}
        for url in selected:
            updated[url] = current[url]
    save_manifest(manifest_path, updated, f"updated after {label} submit of {len(selected)} URL(s)")


if __name__ == "__main__":
    main()
