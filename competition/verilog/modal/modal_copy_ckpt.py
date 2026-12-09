"""Copy one checkpoint from the private save repo into the training volume, where modal_sample serves trained
models (/g/runs/<run>/sft/checkpoint-<step>), and verify every file and size against the Hub. CPU only.
    ~/.modal-venv/bin/modal run modal_copy_ckpt.py --repo-path train-<stamp>/checkpoint-<step> --run <run name>"""
import modal

app = modal.App("halo-chip-copy")
volume = modal.Volume.from_name("halo-chip-g")
image = modal.Image.debian_slim().pip_install("huggingface_hub>=0.34")


@app.function(image=image, volumes={"/g": volume}, secrets=[modal.Secret.from_name("hf-grpo")], cpu=4, memory=8192,
              timeout=3600, retries=0)
def copy(repo_path: str, run: str) -> str:
    import os
    import shutil
    from huggingface_hub import HfApi, snapshot_download
    repo = "oguzserdar/halo-grpo-r1"
    dest = f"/g/runs/{run}/sft/checkpoint-{repo_path.rsplit('-', 1)[1]}"
    if os.path.exists(dest):
        return f"COPY BAD {dest} exists"
    tmp = f"/g/runs/{run}/.download"
    snapshot_download(repo, allow_patterns=[f"{repo_path}/*"], ignore_patterns=[f"{repo_path}/resume_adapter/*"],
                      local_dir=tmp)
    shutil.move(f"{tmp}/{repo_path}", dest)
    shutil.rmtree(tmp, ignore_errors=True)
    remote = {f.path[len(repo_path) + 1:]: f.size for f in HfApi().list_repo_tree(repo, path_in_repo=repo_path, recursive=True)
              if getattr(f, "size", None) is not None and "/resume_adapter/" not in f.path}
    local = {os.path.relpath(os.path.join(d, f), dest): os.path.getsize(os.path.join(d, f))
             for d, _, fs in os.walk(dest) for f in fs}
    volume.commit()
    bad = [k for k, v in remote.items() if local.get(k) != v]
    return f"COPY {'OK' if not bad and remote else 'BAD ' + ' '.join(bad[:5])} {len(remote)} files -> {dest}"


@app.local_entrypoint()
def main(repo_path: str, run: str):
    print(copy.remote(repo_path, run))
