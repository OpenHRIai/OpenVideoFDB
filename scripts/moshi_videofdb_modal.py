"""Moshi as an audio-only agent on a manifest, by offline stepped replay on Modal.

Each clip's user audio is fed into Moshi one 80 ms step at a time; the audio Moshi emits at a step is placed
at that step's time.  This is model time: it leaves out the time a served model spends computing a step and
on the network, so latencies are a lower bound for a live deployment.  Moshi takes no text prompt, so the
clip's system prompt is not used, and no video is read (audio in, audio out).

Models: `base` (released `kyutai/moshiko-pytorch-bf16`) or the name of a LoRA model trained by the dualplex
action-token experiments (folder `full-1/exp1/<name>/` on a Modal Volume of the action-token experiments).

Run (from the repository root):
    uv run --with modal python scripts/moshi_videofdb_modal.py --model base --out runs_nv/moshi_base_a2a
    uv run --with modal python scripts/moshi_videofdb_modal.py --model lead8-drop0-human-cancel \
        --out runs_nv/moshi_human_cancel_a2a

Writes per clip `<out>/<run dir>/agent.wav` (16 kHz), `run.json`, `events.jsonl`, `tokens.npy` (Moshi's text
token and 8 audio tokens per step, -1 before the model's first output) and `<out>/replay_meta.json`.  The same
tokens and audio are saved per batch on the Volume under `full-1/videofdb/<model>/seed<seed>/` (the model's
output only; no benchmark audio is stored there).  Then: `ovfdb score-timing <out> --manifest <manifest>`.
"""

import argparse
import datetime as dt
import json
import math
import time
from pathlib import Path

import modal

HF_REPO = "kyutai/moshiko-pytorch-bf16"
DATA = "/data"
RUN_NAME = "full-1"
STEP_S = 0.08
FRAME = 1920
SR = 24000

app = modal.App("ovfdb-moshi-videofdb")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libportaudio2", "libsndfile1")
    .pip_install("moshi==0.2.13", "scipy")
    .env({"HF_HOME": "/cache/hf"})
)
hf_cache = modal.Volume.from_name("dualplex-action-tokens-hf", create_if_missing=True)
data_vol = modal.Volume.from_name("dualplex-action-tokens", create_if_missing=True)


@app.cls(image=image, gpu="L40S", cpu=4.0, memory=32768, timeout=2 * 60 * 60, max_containers=3,
         volumes={"/cache/hf": hf_cache, DATA: data_vol})
class MoshiReplay:
    name: str = modal.parameter()

    @modal.enter()
    def load(self):
        import numpy as np
        import torch
        from moshi.models import LMGen, loaders
        from safetensors.torch import load_file

        torch.set_grad_enabled(False)
        self.torch, self.np = torch, np
        self.lead, self.cancel_id = 8, None
        if self.name == "base":
            ci = loaders.CheckpointInfo.from_hf_repo(HF_REPO)
            lm = ci.get_moshi(device="cuda", dtype=torch.bfloat16)
        else:
            folder = Path(DATA) / RUN_NAME / "exp1" / self.name
            meta = json.loads((folder / "meta.json").read_text())
            self.lead, self.cancel_id = meta["lead_steps"], meta.get("cancel_id")
            ci = loaders.CheckpointInfo.from_hf_repo(HF_REPO)
            lm = ci.get_moshi(device="cuda", dtype=torch.bfloat16, lm_kwargs_overrides={
                "gradient_checkpointing": False, "lora": True, "lora_rank": 128, "lora_scaling": 2.0})
            lm = lm.to(device="cuda", dtype=torch.bfloat16)
            weights = load_file(str(folder / "weights.safetensors"))
            res = lm.load_state_dict({k: v.to(device="cuda", dtype=torch.bfloat16) for k, v in weights.items()},
                                     strict=False)
            assert not res.unexpected_keys, res.unexpected_keys[:5]
        lm.eval()
        self.lm = lm
        self.mimi = ci.get_mimi(device="cuda")
        self.lm_gen = LMGen(lm, **ci.lm_gen_config)
        with self.mimi.streaming(1):
            z = torch.zeros(1, 1, FRAME, device="cuda")
            for _ in range(5):
                codes = self.mimi.encode(z)
        self.silence = codes[0, :, 0].clone()
        packed = Path(DATA) / RUN_NAME / "packed.npz"
        self.action_ids = np.load(packed)["action_ids"].tolist() if packed.exists() else []
        hf_cache.commit()

    @modal.method()
    def run_batch(self, batch_index: int, keys: list[str], pcm16k: list[bytes], seed: int) -> dict:
        """keys and 16 kHz int16 mono audio (already with the tail of silence) -> the model's audio and tokens."""
        from scipy.signal import resample_poly

        torch, np, mimi, lm_gen = self.torch, self.np, self.mimi, self.lm_gen
        B = len(keys)
        wavs = [resample_poly(np.frombuffer(b, np.int16).astype(np.float32) / 32768.0, 3, 2).astype(np.float32)
                for b in pcm16k]
        steps_each = [int(math.ceil(len(w) / FRAME)) for w in wavs]
        steps = max(steps_each)
        x = np.zeros((B, steps * FRAME), np.float32)
        for i, w in enumerate(wavs):
            x[i, :len(w)] = w
        x = torch.from_numpy(x).to("cuda")[:, None]
        with mimi.streaming(B):
            pc = torch.cat([mimi.encode(x[:, :, i * FRAME:(i + 1) * FRAME]) for i in range(steps)], dim=2)
        torch.manual_seed(seed + batch_index)
        tokens_out = torch.full((B, 9, steps), -1, dtype=torch.int16, device="cuda")
        t0 = None
        with lm_gen.streaming(B):
            for s in range(steps):
                res = lm_gen._step(pc[:, :, s:s + 1])
                if res is not None:
                    out = res[0] if isinstance(res, tuple) else res
                    tokens_out[:, :, s] = out[:, :, 0].to(torch.int16)
                if s == 19:
                    torch.cuda.synchronize()
                    t0 = time.perf_counter()
        torch.cuda.synchronize()
        ms_per_step = (time.perf_counter() - t0) / max(1, steps - 20) * 1000
        audio = tokens_out[:, 1:].long()
        bad = (audio < 0) | (audio >= self.lm.card)
        audio = torch.where(bad, self.silence[None, :, None].expand_as(audio), audio)
        chunks = []
        with mimi.streaming(B):
            for s in range(steps):
                chunks.append(mimi.decode(audio[:, :, s:s + 1])[:, 0].float().cpu())
        said = torch.cat(chunks, dim=1).numpy()                                   # [B, steps * FRAME] at 24 kHz
        tokens = tokens_out.cpu().numpy()

        folder = Path(DATA) / RUN_NAME / "videofdb" / self.name / f"seed{seed}"
        folder.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            folder / f"batch{batch_index:03d}.npz", keys=np.array(keys), steps_each=np.array(steps_each),
            tokens_out=tokens, agent_pcm24k_int16=(np.clip(said, -1, 1) * 32767).astype(np.int16),
            action_ids=np.array(self.action_ids), cancel_id=-1 if self.cancel_id is None else self.cancel_id,
            lead=self.lead, seed=seed, temp=lm_gen.temp, temp_text=lm_gen.temp_text, ms_per_step=ms_per_step)
        data_vol.commit()

        rows = []
        for i, k in enumerate(keys):
            n = steps_each[i]
            y = resample_poly(said[i, :n * FRAME], 2, 3)
            rows.append({"key": k, "steps": n, "agent_pcm16k": (np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes(),
                         "tokens": tokens[i, :, :n].tobytes()})
        return {"batch_index": batch_index, "rows": rows, "ms_per_step": round(float(ms_per_step), 1),
                "temp": lm_gen.temp, "temp_text": lm_gen.temp_text, "lead": self.lead, "cancel_id": self.cancel_id,
                "action_ids": self.action_ids}


def main() -> None:
    import numpy as np
    import soundfile as sf

    from ovfdb.harness.base import AUDIO_SR, DEFAULT_TAIL_S
    from ovfdb.harness.streamer import load_pcm16k
    from ovfdb.schema import read_manifest, run_dir_names

    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--manifest", default="manifest/nvidia_test.jsonl")
    ap.add_argument("--limit", type=int, default=0, help="first N distinct clips (0 = all)")
    ap.add_argument("--per-batch", type=int, default=8)
    ap.add_argument("--seed", type=int, default=9000)
    ap.add_argument("--tail-s", type=float, default=DEFAULT_TAIL_S)
    a = ap.parse_args()

    samples = list(read_manifest(a.manifest))
    names = run_dir_names(samples)
    clips: dict[str, object] = {}
    for s in samples:
        clips.setdefault(names[(s.clip_id, s.bucket.value)], s)
    out = Path(a.out)
    todo = [(k, s) for k, s in clips.items() if not (out / k / "run.json").exists()]
    if a.limit:
        todo = todo[:a.limit]
    print(f"{len(samples)} rows, {len(clips)} run folders, {len(todo)} to do", flush=True)
    if not todo:
        return

    loaded = []
    for k, s in todo:
        pcm = load_pcm16k(s.user_audio_path) + b"\x00" * (int(a.tail_s * AUDIO_SR) * 2)
        loaded.append((k, s, pcm))
    loaded.sort(key=lambda r: len(r[2]))
    batches = [loaded[i:i + a.per_batch] for i in range(0, len(loaded), a.per_batch)]
    by_key = {k: (s, len(pcm) / 2 / AUDIO_SR) for k, s, pcm in loaded}
    started = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")

    info: dict = {"model": a.model, "manifest": a.manifest, "seed": a.seed, "tail_s": a.tail_s, "batches": []}
    with app.run():
        agent = MoshiReplay(name=a.model)
        args = [(i, [r[0] for r in b], [r[2] for r in b], a.seed) for i, b in enumerate(batches)]
        for res in agent.run_batch.starmap(args, order_outputs=False):
            for row in res["rows"]:
                s, dur = by_key[row["key"]]
                d = out / row["key"]
                d.mkdir(parents=True, exist_ok=True)
                pcm = np.frombuffer(row["agent_pcm16k"], np.int16)[: int(dur * AUDIO_SR)]
                sf.write(d / "agent.wav", pcm, AUDIO_SR, subtype="PCM_16")
                np.save(d / "tokens.npy", np.frombuffer(row["tokens"], np.int16).reshape(9, row["steps"]))
                (d / "events.jsonl").write_text(json.dumps(
                    {"type": "start", "t": 0.0, "n_bytes": 0, "mode": "a2a", "provider": "moshi_offline",
                     "clip_s": s.duration_s}) + "\n")
                run = {"clip_id": s.clip_id, "provider": "moshi_offline", "mode": "a2a",
                       "agent_audio_path": str(d / "agent.wav"), "agent_video_path": None,
                       "model": f"{HF_REPO}" + ("" if a.model == "base" else f" + LoRA {a.model}"),
                       "started_at": started, "drift_ms": 0.0, "events_path": str(d / "events.jsonl"), "errors": [],
                       "meta": {"manifest": a.manifest, "clip_s": s.duration_s, "tail_s": a.tail_s, "seed": a.seed,
                                "path": "offline stepped replay on Modal (model time; no serving or network delay)",
                                "system_prompt_used": False, "step_s": STEP_S, "ms_per_step": res["ms_per_step"],
                                "temp": res["temp"], "temp_text": res["temp_text"], "lead_steps": res["lead"],
                                "cancel_id": res["cancel_id"], "action_ids": res["action_ids"],
                                "batch_index": res["batch_index"]}}
                (d / "run.json").write_text(json.dumps(run, indent=1))
            info["batches"].append({"batch_index": res["batch_index"], "n": len(res["rows"]),
                                    "ms_per_step": res["ms_per_step"]})
            print(f"batch {res['batch_index']}: {len(res['rows'])} clips, {res['ms_per_step']} ms per step", flush=True)
    out.mkdir(parents=True, exist_ok=True)
    (out / "replay_meta.json").write_text(json.dumps(info, indent=1))
    print("done", flush=True)


if __name__ == "__main__":
    main()
