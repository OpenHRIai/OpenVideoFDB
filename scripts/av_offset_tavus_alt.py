"""The 5 Tavus probe sessions of results/av_offset_source.md step 3, on a second Tavus account (key in TAVUS_API_KEY_ALT).

The first account was out of credits. The second account's plan does not include the replica of the stored
runs ("Helen - Casual", r213e42b45b3, phoenix-4.5), so these sessions use another stock phoenix-4.5 replica
("Brooke", rc8992fe8e8e) and a persona created on that account with the harness's own persona body (its id is
kept in runs/av_offset/vendor/tavus_alt_persona.txt; `.tavus_persona` is not touched).
"""
import os
import subprocess
from pathlib import Path

import httpx
from dotenv import dotenv_values

REPO = Path(__file__).resolve().parents[1]
REPL = "rc8992fe8e8e"
A, B = "6286db01-6e2a-4c13-8fad-73c722142a80", "3a639992-7aaf-42a8-8eb7-b8beb7557af8"
C, D = "d8db0ce7-faaa-4d49-8412-097c60b6b5f7", "269ab096-7ec9-4fd3-a056-ee95715eb305"

if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(REPO))
    from ovfdb.harness.providers import playwright_avatar as pa
    k = dotenv_values(REPO / ".env")["TAVUS_API_KEY_ALT"]
    f = REPO / "runs/av_offset/vendor/tavus_alt_persona.txt"
    if not f.exists():
        r = httpx.post(pa.TAVUS_BASE + "/personas", headers={"x-api-key": k, "Content-Type": "application/json"}, timeout=30,
                       json={"persona_name": "ovfdb-harness", "pipeline_mode": "full", "system_prompt": pa.TAVUS_PERSONA_PROMPT, "default_replica_id": REPL})
        r.raise_for_status(); f.write_text(r.json()["persona_id"])
    env = {**os.environ, "TAVUS_API_KEY": k, "TAVUS_PERSONA_ID": f.read_text().strip(), "TAVUS_REPLICA_ID": REPL}
    base = ["uv", "run", "python", "scripts/av_offset_probe.py", "vendor", "--vendor", "tavus"]
    subprocess.run(base + ["--rows", D, A, B, C], env=env, cwd=REPO, check=False)
    subprocess.run(base + ["--rows", A, "--tag", "_repeat"], env=env, cwd=REPO, check=False)
