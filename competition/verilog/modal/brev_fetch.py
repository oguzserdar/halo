"""Download the model to serve into /g/r1 inside the container: a public repo whole, or one folder of a (private) repo
(HUB_PATH, its resume_adapter left out; HF_TOKEN from the env file)."""
import os, shutil
from huggingface_hub import snapshot_download
hub, sub = os.environ["HUB"], os.environ.get("HUB_PATH", "")
if sub:
    snapshot_download(hub, allow_patterns=[f"{sub}/*"], ignore_patterns=[f"{sub}/resume_adapter/*"], local_dir="/g/dl")
    shutil.move(f"/g/dl/{sub}", "/g/r1")
else:
    snapshot_download(hub, local_dir="/g/r1")
print("FETCHED", sorted(os.listdir("/g/r1"))[:6])
