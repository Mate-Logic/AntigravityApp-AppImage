#!/usr/bin/env python3
"""Resolve, download, and verify Google's official Antigravity AppImages.

Google publishes official AppImages of Antigravity (the desktop agent, not
the IDE) for Linux x86_64 and aarch64, but does not link them on its download
page.  They live next to the linked ``Antigravity.tar.gz`` and in the
auto-update manifest the app itself reads (``resources/app-update.yml`` inside
the official archive points to it).

Two sources are consulted:

* The x64 auto-update manifest, which lists the AppImage with a SHA-512.
* The official download page, which links the ``.tar.gz`` of each build and
  usually receives a new version a few days before the manifest.

The newest build of the two wins.  When the chosen build is the one in the
manifest, the x64 download must match the vendor SHA-512 and size.  There is
no ARM manifest, so the aarch64 AppImage is taken from the same build folder
and checked to be an aarch64 ELF binary.

Nothing is compiled or repackaged here: the files are downloaded as they are.
"""

from __future__ import annotations

import base64
import gzip
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


MANIFEST_URL = (
    "https://antigravity-hub-auto-updater-974169037036.us-central1.run.app"
    "/manifest/latest-x64-linux.yml"
)
DOWNLOAD_PAGE = "https://antigravity.google/download"
BUILD_RE = re.compile(
    r"(https://storage\.googleapis\.com/antigravity-public/antigravity-hub/"
    r"(\d+(?:\.\d+)+)-\d+)/linux-x64/Antigravity\.(?:tar\.gz|AppImage)"
)
USER_AGENT = "AntigravityApp-AppImage"
REPOSITORY = os.environ.get("GITHUB_REPOSITORY", "")

# Google's folder name -> (AppImage architecture name, ELF e_machine).
ARCHES = {
    "linux-x64": ("x86_64", 0x3E),
    "linux-arm": ("aarch64", 0xB7),
}


def request(url: str, timeout: int = 60) -> bytes:
    return urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=timeout).read()


def request_text(url: str) -> str:
    data = request(url)
    return (gzip.decompress(data) if data.startswith(b"\x1f\x8b") else data).decode("utf-8")


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def from_manifest() -> dict:
    manifest = request_text(MANIFEST_URL)
    version = re.search(r"^version:\s*(\S+)\s*$", manifest, re.M)
    entries = re.findall(
        r"-\s*url:\s*(\S+)\s+sha512:\s*(\S+)\s+size:\s*(\d+)", manifest
    )
    for url, sha512, size in entries:
        match = BUILD_RE.match(url)
        if match and url.endswith("/Antigravity.AppImage"):
            if version and version.group(1) != match.group(2):
                raise RuntimeError(f"Manifest version {version.group(1)} does not match {url}")
            return {
                "base": match.group(1),
                "version": match.group(2),
                "sha512": base64.b64decode(sha512).hex(),
                "size": int(size),
            }
    raise RuntimeError("The update manifest has no linux-x64 AppImage entry")


def from_download_page() -> dict:
    builds = {(m.group(1), m.group(2)) for m in BUILD_RE.finditer(request_text(DOWNLOAD_PAGE))}
    if not builds:
        raise RuntimeError("The download page links no linux-x64 Antigravity build")
    base, version = max(builds, key=lambda build: version_key(build[1]))
    return {"base": base, "version": version}


def latest_source_hashes() -> set[str]:
    """Return the official AppImage digests the latest release was made from."""
    if "/" not in REPOSITORY:
        return set()
    api = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
    headers = {"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        release = json.loads(urlopen(Request(api, headers=headers), timeout=30).read())
    except HTTPError as error:
        if error.code == 404:
            return set()
        raise
    for asset in release.get("assets", []):
        if asset.get("name") == "SOURCE-SHA256":
            text = request_text(asset["browser_download_url"])
            return {line.split()[0].lower() for line in text.splitlines() if line.strip()}
    return set()


def output(name: str, value: str) -> None:
    print(f"{name}={value}")
    output_file = os.environ.get("GITHUB_OUTPUT")
    if output_file:
        with Path(output_file).open("a", encoding="utf-8") as file:
            file.write(f"{name}={value}\n")


def main() -> int:
    candidates = []
    manifest = None
    try:
        manifest = from_manifest()
        candidates.append(manifest)
    except (HTTPError, URLError, OSError, RuntimeError, ValueError) as error:
        print(f"WARNING: update manifest failed ({error})", file=sys.stderr)
    try:
        candidates.append(from_download_page())
    except (HTTPError, URLError, OSError, RuntimeError) as error:
        print(f"WARNING: download page failed ({error})", file=sys.stderr)
    if not candidates:
        raise RuntimeError("No official source could be resolved")

    build = max(candidates, key=lambda item: version_key(item["version"]))
    vendor = manifest if manifest and manifest["base"] == build["base"] else None
    print(f"Using build {build['base']}", file=sys.stderr)

    source_dir = Path.cwd() / "source"
    source_dir.mkdir(parents=True, exist_ok=True)
    source_lines = []
    for folder, (arch, machine) in ARCHES.items():
        url = f"{build['base']}/{folder}/Antigravity.AppImage"
        data = request(url, timeout=600)
        if data[:4] != b"\x7fELF" or data[8:11] != b"AI\x02":
            raise RuntimeError(f"{url} is not a type 2 AppImage")
        if int.from_bytes(data[18:20], "little") != machine:
            raise RuntimeError(f"{url} is not an {arch} binary")
        if folder == "linux-x64" and vendor:
            sha512 = hashlib.sha512(data).hexdigest()
            if sha512 != vendor["sha512"] or len(data) != vendor["size"]:
                raise RuntimeError(
                    f"{url} SHA-512 {sha512} does not match the vendor checksum {vendor['sha512']}"
                )
        path = source_dir / f"Antigravity-{arch}.AppImage"
        path.write_bytes(data)
        sha256 = hashlib.sha256(data).hexdigest()
        source_lines.append(f"{sha256}  {folder}/Antigravity.AppImage")
        output(f"url_{arch}", url)
        output(f"sha256_{arch}", sha256)

    (source_dir / "SOURCE-SHA256").write_text("\n".join(source_lines) + "\n", encoding="utf-8")
    current = {line.split()[0] for line in source_lines}

    output("version", build["version"])
    output("build_url", build["base"])
    output("vendor_verified", str(vendor is not None).lower())
    output("changed", str(current != latest_source_hashes()).lower())
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (HTTPError, URLError, OSError, RuntimeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
