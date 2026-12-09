#!/usr/bin/env python3
"""Download every raw input of the project into data/raw/.

All data in data/ must be re-creatable with this script. Sources are pinned
(git commit or Zenodo record + md5) so that a re-download gives identical files.
After each run, data/raw/MANIFEST.json records what was fetched, from where and when.

Usage:
    python scripts/download_data.py --list
    python scripts/download_data.py                  # all required sources
    python scripts/download_data.py --only shiu_model flywire_annotations
    python scripts/download_data.py --include-optional

If a download fails the script stops with a non-zero exit code and names the
host. Never replace a failed download with synthetic data.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RAW = Path(os.environ.get("FRM_DATA_DIR", REPO_ROOT / "data")) / "raw"

ZENODO_FLYWIRE_783 = "https://zenodo.org/api/records/10676866/files/{name}/content"


@dataclass
class Source:
    name: str
    description: str
    kind: str  # "git" | "http" | "manual"
    url: str | None = None
    commit: str | None = None          # for kind == "git"
    files: dict[str, str] = field(default_factory=dict)  # http: filename -> "md5:<hex>"
    optional: bool = False
    note: str = ""


SOURCES: list[Source] = [
    Source(
        name="shiu_model",
        description=(
            "Shiu et al. whole-brain LIF model code + FlyWire v783 connectivity "
            "(Connectivity_783.parquet) and neuron list (Completeness_783.csv)."
        ),
        kind="git",
        url="https://github.com/philshiu/Drosophila_brain_model.git",
        commit="91bdd1e7dcf193f3e7ca5a8933497fcef63b7960",  # HEAD of main on 2026-12-09
        note="~190 MB. MIT licence. Also contains the older v630 files used in the paper.",
    ),
    Source(
        name="flywire_annotations",
        description=(
            "FlyWire v783 neuron annotations (cell_type, hemibrain_type, super_class, "
            "top_nt, ...): supplemental_files/Supplemental_file1_neuron_annotations.tsv."
        ),
        kind="git",
        url="https://github.com/flyconnectome/flywire_annotations.git",
        commit="a83b2776d60d5764cef36b927f5f9679c16c47a2",  # HEAD of main on 2026-12-09
        note="Annotations are updated over time; the pinned commit fixes the version used.",
    ),
    Source(
        name="flywire_zenodo_783",
        description=(
            "FlyWire Consortium, 'FlyWire Whole-brain Connectome Connectivity Data', "
            "v783, Zenodo doi:10.5281/zenodo.10676866 (CC-BY-4.0). Proofread connection "
            "table and per-neuron neuropil synapse counts."
        ),
        kind="http",
        url=ZENODO_FLYWIRE_783,
        files={
            "proofread_root_ids_783.npy": "md5:e0e6c19732fd8c7a4e39a2d170105421",
            "per_neuron_neuropil_count_pre_783.feather": "md5:90fcdb42c1ba05ed92820840fa1e6ba0",
            "per_neuron_neuropil_count_post_783.feather": "md5:bb5999f10920ade803d9f37097a43a56",
            "proofread_connections_783.feather": "md5:f48f972d262323a102aed49af1396b8a",
        },
        optional=True,
        note=(
            "~1.1 GB. Only needed for neuropil-level analyses or to rebuild the Shiu "
            "connectivity table. flywire_synapses_783.feather (9.5 GB) is deliberately excluded."
        ),
    ),
    Source(
        name="fly_cell_atlas_head",
        description="Fly Cell Atlas single-nucleus RNA-seq, head (10x), with cell type annotations.",
        kind="manual",
        url=None,
        note=(
            "NOT YET PINNED. flycellatlas.org, cloud.flycellatlas.org and scope.aertslab.org "
            "refused connections from the development container on 2026-12-09, so no download "
            "URL or checksum has been verified. Fill in url/files once a reachable, verified "
            "source is opened (e.g. from Kaggle), and record the choice in notes/decisions.md."
        ),
    ),
]


class DownloadError(RuntimeError):
    pass


def host_of(url: str) -> str:
    return urlparse(url).hostname or url


def md5sum(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def fetch_git(src: Source, dest: Path) -> dict:
    assert src.url and src.commit
    try:
        if not (dest / ".git").exists():
            dest.mkdir(parents=True, exist_ok=True)
            subprocess.run(["git", "init", "-q", str(dest)], check=True)
            subprocess.run(["git", "-C", str(dest), "remote", "add", "origin", src.url], check=True)
        subprocess.run(
            ["git", "-C", str(dest), "fetch", "-q", "--depth", "1", "origin", src.commit], check=True
        )
        subprocess.run(["git", "-C", str(dest), "checkout", "-q", "--force", "FETCH_HEAD"], check=True)
    except subprocess.CalledProcessError as e:
        raise DownloadError(f"git fetch failed for host {host_of(src.url)} ({src.url}): {e}") from e
    head = subprocess.run(
        ["git", "-C", str(dest), "rev-parse", "HEAD"], check=True, capture_output=True, text=True
    ).stdout.strip()
    if head != src.commit:
        raise DownloadError(f"{src.name}: checked out {head}, expected {src.commit}")
    return {"commit": head}


def fetch_http(src: Source, dest: Path) -> dict:
    assert src.url
    dest.mkdir(parents=True, exist_ok=True)
    out = {}
    for fname, checksum in src.files.items():
        algo, expected = checksum.split(":", 1)
        assert algo == "md5", checksum
        target = dest / fname
        if target.exists() and md5sum(target) == expected:
            print(f"  {fname}: present, checksum ok")
            out[fname] = checksum
            continue
        url = src.url.format(name=fname)
        tmp = target.with_suffix(target.suffix + ".part")
        print(f"  {fname}: downloading from {host_of(url)}")
        try:
            with requests.get(url, stream=True, timeout=60) as r:
                r.raise_for_status()
                with tmp.open("wb") as f:
                    for block in r.iter_content(1 << 20):
                        f.write(block)
        except requests.RequestException as e:
            tmp.unlink(missing_ok=True)
            raise DownloadError(f"HTTP download failed for host {host_of(url)} ({url}): {e}") from e
        got = md5sum(tmp)
        if got != expected:
            tmp.unlink(missing_ok=True)
            raise DownloadError(f"{fname}: md5 {got} != expected {expected} (host {host_of(url)})")
        tmp.rename(target)
        out[fname] = checksum
    return {"files": out}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW)
    ap.add_argument("--only", nargs="+", metavar="NAME", help="download only these sources")
    ap.add_argument("--include-optional", action="store_true")
    ap.add_argument("--list", action="store_true", help="list sources and exit")
    args = ap.parse_args(argv)

    by_name = {s.name: s for s in SOURCES}
    if args.list:
        for s in SOURCES:
            flag = "optional" if s.optional else "required"
            print(f"{s.name} [{s.kind}, {flag}]\n  {s.description}\n  {s.url}\n  {s.note}\n")
        return 0

    if args.only:
        unknown = set(args.only) - by_name.keys()
        if unknown:
            ap.error(f"unknown source(s): {sorted(unknown)}")
        selected = [by_name[n] for n in args.only]
    else:
        selected = [s for s in SOURCES if args.include_optional or not s.optional]

    args.raw_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = args.raw_dir / "MANIFEST.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}

    status = 0
    for src in selected:
        print(f"[{src.name}]")
        if src.kind == "manual":
            print(f"  ERROR: no verified download for this source yet.\n  {src.note}", file=sys.stderr)
            status = 2
            continue
        dest = args.raw_dir / src.name
        try:
            info = fetch_git(src, dest) if src.kind == "git" else fetch_http(src, dest)
        except DownloadError as e:
            print(f"  ERROR: {e}", file=sys.stderr)
            print("  Stopping. Do not substitute synthetic data; report the host above.", file=sys.stderr)
            return 1
        manifest[src.name] = {
            "url": src.url,
            **info,
            "downloaded_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
        print("  ok")
    return status


if __name__ == "__main__":
    sys.exit(main())
