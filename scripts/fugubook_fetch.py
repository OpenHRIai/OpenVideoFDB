"""Copy fugubook avatar-to-avatar sessions from the recordings bucket to ``data/fugubook/raw/`` (WS11).

For every session folder in the bucket that has a video of both sides, fetch ``track_a`` and ``track_b`` (the
``.mp4`` when it exists, else the ``.webm``) and the small json files next to them (``lanes_*.json``,
``transcript.json``, ``session.json``).  Needs the ``gcloud`` CLI signed in with read access to the bucket, and the
bucket's address in the environment variable ``FUGUBOOK_BUCKET`` (``gs://<name>``).

    uv run python scripts/fugubook_fetch.py                       # all sessions
    uv run python scripts/fugubook_fetch.py --sessions room_ff6f976fa082 --also-webm

``--also-webm`` additionally fetches the ``.webm`` where an ``.mp4`` exists (to compare the two containers).
Files already present with the right size are skipped.  Nothing here goes into git (``/data/`` is ignored).
"""

from __future__ import annotations

import argparse
import os
import json
import re
import subprocess
from collections import defaultdict
from pathlib import Path

BUCKET = os.environ.get("FUGUBOOK_BUCKET", "")   # the recordings bucket, as gs://<name>
OUT = Path("data/fugubook/raw")
SMALL = ("lanes_a.json", "lanes_b.json", "transcript.json", "session.json")
_LINE = re.compile(r"\s*(\d+)\s+(\S+)\s+(gs://\S+)$")


def list_bucket(bucket: str = BUCKET) -> dict[str, dict[str, tuple[int, str]]]:
    """{session: {file name: (size in bytes, upload time)}} for every object inside a session folder."""
    out = subprocess.run(["gcloud", "storage", "ls", "-l", "-r", bucket + "/"], check=True, capture_output=True, text=True)
    sessions: dict[str, dict[str, tuple[int, str]]] = defaultdict(dict)
    for line in out.stdout.splitlines():
        m = _LINE.match(line)
        if not m:
            continue
        rel = m[3][len(bucket) + 1:]
        if "/" not in rel:
            continue                       # top-level voice recordings
        session, name = rel.split("/", 1)
        sessions[session][name] = (int(m[1]), m[2])
    return dict(sessions)


def pick_files(files: dict[str, tuple[int, str]], also_webm: bool = False) -> list[str] | None:
    """Names to fetch for one session, or None when a side has no video."""
    names: list[str] = []
    for side in "ab":
        mp4, webm = f"track_{side}.mp4", f"track_{side}.webm"
        if mp4 in files:
            names.append(mp4)
            if also_webm and webm in files:
                names.append(webm)
        elif webm in files:
            names.append(webm)
        else:
            return None
    return names + [n for n in SMALL if n in files]


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--sessions", nargs="*", help="session ids (default: all with two videos)")
    ap.add_argument("--also-webm", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if not BUCKET:
        raise SystemExit("set FUGUBOOK_BUCKET to the recordings bucket (gs://<name>)")
    sessions = list_bucket()
    todo: list[tuple[str, Path]] = []
    index = {}
    n_bytes = 0
    for session in sorted(sessions):
        if a.sessions and session not in a.sessions:
            continue
        files = sessions[session]
        names = pick_files(files, a.also_webm)
        if names is None:
            continue
        index[session] = {"uploaded": min(t for _, t in files.values()), "files": names}
        for n in names:
            dst = a.out / session / n
            if dst.exists() and dst.stat().st_size == files[n][0]:
                continue
            todo.append((f"{BUCKET}/{session}/{n}", dst))
            n_bytes += files[n][0]
    print(f"{len(index)} sessions with two videos; {len(todo)} files to fetch, {n_bytes / 1e9:.2f} GB")
    if a.dry_run:
        return
    a.out.mkdir(parents=True, exist_ok=True)
    ix = a.out / "index.json"                       # merged, so a partial fetch does not drop earlier sessions
    old = json.loads(ix.read_text()) if ix.exists() else {}
    ix.write_text(json.dumps({**old, **index}, indent=1, sort_keys=True))
    by_dir: dict[Path, list[str]] = defaultdict(list)
    for src, dst in todo:
        by_dir[dst.parent].append(src)
    for i, (d, srcs) in enumerate(sorted(by_dir.items())):
        d.mkdir(parents=True, exist_ok=True)
        subprocess.run(["gcloud", "storage", "cp", *srcs, str(d) + "/"], check=True, capture_output=True)
        if (i + 1) % 10 == 0:
            print(f"  {i + 1}/{len(by_dir)} sessions")
    print("done")


if __name__ == "__main__":
    main()
