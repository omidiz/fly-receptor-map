# data/

Everything in this folder except this file is git-ignored.

Re-create it with:

```bash
python scripts/download_data.py            # required sources
python scripts/download_data.py --list     # what is downloaded, from where, pinned to what
```

- `raw/` — untouched downloads, one sub-folder per source; `raw/MANIFEST.json` records URL, commit or checksum, and download time.
- `processed/` — derived files, always produced by a script in `scripts/`; never edit by hand.
