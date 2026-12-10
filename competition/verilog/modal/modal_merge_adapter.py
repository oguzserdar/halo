"""Merge a Halo GRPO adapter (resume_adapter/, native expert LoRA) onto the base its adapter_config.json names, on CPU
in Halo's hopper image, with Halo's own scripts/after_training/merge_peft_adapters.py (streaming, shard by shard), and
write the merged model where modal_sample serves trained models: /g/runs/<run>/sft/checkpoint-<step>. The adapter
comes from the private save repo (secret hf-grpo); the base (a public repo) is cached on the volume under /g/hf.
    G_SRC=<clean Halo export> ~/.modal-venv/bin/modal run modal_merge_adapter.py \
        --repo-path train-<stamp>/checkpoint-<step> --run <run name>"""
import os
from pathlib import Path

import modal

G_SRC = Path(os.environ.get("G_SRC", "/halo"))
image = (modal.Image.from_registry("public.ecr.aws/whitecircle/halo:hopper-1.3.0")
         .add_local_dir(G_SRC, "/halo", ignore=["**/__pycache__/**", "**/.DS_Store", ".git/**"]))
app = modal.App("halo-chip-merge", image=image)
volume = modal.Volume.from_name("halo-chip-g")


def rename_checkpoint(src: Path, dst: Path, old: str, new: str) -> int:
    """Copy the checkpoint folder src to dst with every safetensors key starting ``old`` respelled ``new`` (shard by
    shard, the index rewritten to match, other files copied); returns the number of keys renamed."""
    import json
    import shutil
    from safetensors import safe_open
    from safetensors.torch import save_file
    dst.mkdir(parents=True)
    renamed = 0
    for f in sorted(src.iterdir()):
        if f.suffix == ".safetensors":
            with safe_open(str(f), framework="pt") as h:
                meta = h.metadata()
                tensors = {}
                for k in h.keys():
                    nk = new + k[len(old):] if k.startswith(old) else k
                    renamed += nk != k
                    tensors[nk] = h.get_tensor(k)
            save_file(tensors, str(dst / f.name), metadata=meta)
            del tensors
        elif f.name == "model.safetensors.index.json":
            idx = json.loads(f.read_text())
            idx["weight_map"] = {(new + k[len(old):] if k.startswith(old) else k): v for k, v in idx["weight_map"].items()}
            (dst / f.name).write_text(json.dumps(idx, indent=2))
        elif f.is_file():
            shutil.copy(f, dst / f.name)
    return renamed


@app.function(volumes={"/g": volume}, secrets=[modal.Secret.from_name("hf-grpo")], cpu=8, memory=65536,
              timeout=3 * 3600, retries=0, ephemeral_disk=524288)
def merge(repo_path: str, run: str) -> str:
    import json
    import subprocess
    from huggingface_hub import snapshot_download
    repo = "oguzserdar/halo-grpo-r1"
    dest = Path(f"/g/runs/{run}/sft/checkpoint-{repo_path.rsplit('-', 1)[1]}")
    if dest.exists():
        return f"MERGE BAD {dest} exists"
    snapshot_download(repo, allow_patterns=[f"{repo_path}/resume_adapter/*"], local_dir="/tmp/a")
    adapter = Path("/tmp/a") / repo_path / "resume_adapter"
    cfg = json.loads((adapter / "adapter_config.json").read_text())
    tmp = Path("/tmp/merged")
    env = dict(os.environ, HF_HOME="/g/hf", PYTHONPATH="/halo")
    # Halo's streaming planner names expert tensors by module path (model.layers...), while every Nemotron-H
    # checkpoint stores them as backbone.layers...: merge on a copy of the base with backbone. -> model., then rename
    # the output back. A test merge of round 1's adapter onto its base must reproduce the published round-1 tensors.
    base_src = Path(snapshot_download(cfg["base_model_name_or_path"], revision=cfg["revision"], cache_dir="/g/hf/hub"))
    base = Path("/tmp/base_model_keys")
    renamed = rename_checkpoint(base_src, base, "backbone.", "model.")
    cfg_local = dict(cfg, base_model_name_or_path=str(base), revision=None)
    (adapter / "adapter_config.json").write_text(json.dumps(cfg_local, indent=2))
    print("base renamed", renamed)
    run_ = subprocess.run(["python", "scripts/after_training/merge_peft_adapters.py", "--adapter_dir", str(adapter),
                           "--output_dir", str(tmp), "--streaming"], cwd="/halo", env=env, capture_output=True,
                          text=True)
    print(run_.stdout[-3000:], run_.stderr[-3000:])
    if run_.returncode != 0:
        return f"MERGE BAD rc {run_.returncode}"
    if not sorted(tmp.glob("model*.safetensors")) or not (tmp / "config.json").exists():
        return "MERGE BAD no shards or config"
    final = Path("/tmp/final")
    back = rename_checkpoint(tmp, final, "model.", "backbone.")
    print("output renamed back", back)
    shards = sorted(final.glob("model*.safetensors"))
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cp", "-r", str(final), str(dest)], check=True)
    volume.commit()
    size = sum(f.stat().st_size for f in dest.iterdir() if f.is_file())
    return (f"MERGE OK base {cfg.get('base_model_name_or_path')}@{cfg.get('revision')} "
            f"{len(shards)} shards {size / 1e9:.1f} GB -> {dest}")


@app.function(volumes={"/g": volume}, cpu=8, memory=65536, timeout=2 * 3600, retries=0, ephemeral_disk=524288)
def compare(dest: str, repo: str) -> str:
    """Every tensor of the merged folder ``dest`` against the same key of the public ``repo``: exact equality."""
    import json
    import torch
    from huggingface_hub import snapshot_download
    from safetensors import safe_open
    ref = Path(snapshot_download(repo, allow_patterns=["*.safetensors", "*.json"], local_dir="/tmp/ref"))
    mine = {k: v for k, v in json.loads((Path(dest) / "model.safetensors.index.json").read_text())["weight_map"].items()}
    theirs = json.loads((ref / "model.safetensors.index.json").read_text())["weight_map"]
    if set(mine) != set(theirs):
        return f"COMPARE BAD keys differ: only mine {sorted(set(mine) - set(theirs))[:3]} only theirs {sorted(set(theirs) - set(mine))[:3]}"
    bad, maxdiff, handles = [], 0.0, {}
    def get(folder, shard, key):
        h = handles.setdefault((folder, shard), safe_open(str(Path(folder) / shard), framework="pt"))
        return h.get_tensor(key)
    for k in sorted(mine):
        a, b = get(dest, mine[k], k), get(str(ref), theirs[k], k)
        if a.shape != b.shape or a.dtype != b.dtype or not torch.equal(a, b):
            bad.append(k)
            if a.shape == b.shape:
                maxdiff = max(maxdiff, (a.float() - b.float()).abs().max().item())
    return f"COMPARE {'OK' if not bad else 'BAD'} {len(mine)} keys, {len(bad)} differ, max abs diff {maxdiff:.3g} {bad[:3]}"


@app.function(volumes={"/g": volume}, secrets=[modal.Secret.from_name("hf-grpo")], cpu=4, memory=16384,
              timeout=2 * 3600, retries=0)
def upload(dest: str, path_in_repo: str) -> str:
    """Upload a merged folder from the volume to the private save repo, then compare every file's size with the Hub."""
    import os
    from huggingface_hub import HfApi
    api, repo = HfApi(), "oguzserdar/halo-grpo-r1"
    api.upload_folder(repo_id=repo, folder_path=dest, path_in_repo=path_in_repo)
    remote = {f.path[len(path_in_repo) + 1:]: f.size for f in api.list_repo_tree(repo, path_in_repo=path_in_repo, recursive=True)
              if getattr(f, "size", None) is not None}
    local = {f: os.path.getsize(os.path.join(dest, f)) for f in os.listdir(dest) if os.path.isfile(os.path.join(dest, f))}
    bad = [k for k, v in local.items() if remote.get(k) != v]
    return f"UPLOAD {'OK' if not bad else 'BAD ' + ' '.join(bad[:5])} {len(local)} files -> {repo}/{path_in_repo}"


@app.local_entrypoint()
def main(repo_path: str, run: str, compare_repo: str = "", upload_to: str = ""):
    out = merge.remote(repo_path, run)
    print(out)
    if compare_repo and out.startswith("MERGE OK"):
        print(compare.remote(out.rsplit("-> ", 1)[1], compare_repo))
    if upload_to and out.startswith("MERGE OK"):
        print(upload.remote(out.rsplit("-> ", 1)[1], upload_to))
