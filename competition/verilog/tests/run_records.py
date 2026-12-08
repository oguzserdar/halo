"""Test helpers: completion records and a sampler settings sidecar shaped like eval/sample_completions.py writes them."""

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from eval.answers import SEED_DERIVATION, request_seed  # noqa: E402
from prompts import PROMPT_VERSION  # noqa: E402
from tasksets import load_taskset  # noqa: E402

RUN_SEED = 7
MODEL = "test"
REVISION = "0123456789abcdef"


def meta(task):
    return json.loads((ROOT / "tasks" / task / "meta.json").read_text())


def record(task, text, source=f"model:{MODEL}", cid="c"):
    """A completion record for a hand-written task (sample_index and request_seed are filled by write_run)."""
    return {"task": task, "task_dir": f"tasks/{task}", "spec_sha256": meta(task)["sha256"]["spec.md"],
            "completion_id": cid, "source": source,
            "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}


def settings_for(tasks="hand-train", n=8, **over):
    t = load_taskset(tasks)
    return {"prompt_version": PROMPT_VERSION, "taskset": t.name, "role": t.role, "taskset_digest": t.digest,
            "tasks": t.ids, "n": n, "temperature": 0.8, "top_p": 0.95, "max_tokens": 4096, "seed": RUN_SEED,
            "seed_derivation": SEED_DERIVATION, "chat_template_kwargs": {"enable_thinking": False}, "token_ids": True,
            "model": MODEL,
            **over}


def write_run(lines, tasks="hand-train", n=8, settings=None, fill_slots=True) -> Path:
    """Write the records (model records get the next free sample_index of their task and its request_seed) and the
    settings sidecar; return the completions path."""
    d = Path(tempfile.mkdtemp())
    path = d / "completions.jsonl"
    next_index = {}
    out = []
    for x in lines:
        x = dict(x)
        if fill_slots and str(x.get("source") or "").startswith("model:") and "sample_index" not in x:
            i = next_index.get(x["task"], 0)
            next_index[x["task"]] = i + 1
            x["sample_index"], x["request_seed"] = i, request_seed((settings or {}).get("seed", RUN_SEED), x["task"], i)
            if x["completion_id"] == "c":
                x["completion_id"] = f"{x['task']}/{MODEL}/s{i}"
        out.append(x)
    path.write_text("".join(json.dumps(x) + "\n" for x in out))
    (d / "completions.jsonl.settings.json").write_text(json.dumps(settings or settings_for(tasks, n)))
    return path


TEACHER = "example-org/teacher-model"


def teacher_settings_for(tasks="hand-train", n=4, **over):
    t = load_taskset(tasks)
    return {"origin": "teacher", "api": "openrouter", "model": TEACHER, "prompt_version": PROMPT_VERSION,
            "taskset": t.name, "taskset_digest": t.digest, "tasks": t.ids, "n": n, "temperature": 0.6, "top_p": 0.95,
            "max_tokens": 16384, **over}


def teacher_record(task, text, model=TEACHER, provider="ExampleProvider", **msg_extra):
    """A teacher answer as the OpenRouter sampler writes it (sample_index and completion_id filled by
    write_teacher_run)."""
    return {"task": task, "task_dir": f"tasks/{task}", "spec_sha256": meta(task)["sha256"]["spec.md"],
            "completion_id": "c", "source": f"model:{model}", "provider": provider,
            "usage": {"prompt_tokens": 500, "completion_tokens": 900, "cost": 0.001},
            "message": {"role": "assistant", "content": text, **msg_extra}, "finish_reason": "stop"}


def write_teacher_run(lines, tasks="hand-train", n=4, settings=None) -> Path:
    d = Path(tempfile.mkdtemp())
    path = d / "teacher.jsonl"
    next_index, out = {}, []
    for x in lines:
        x = dict(x)
        if "sample_index" not in x:
            i = next_index.get(x["task"], 0)
            next_index[x["task"]] = i + 1
            x["sample_index"] = i
        if x["completion_id"] == "c":
            x["completion_id"] = f"{x['task']}/{x['source'][6:]}/t{x['sample_index']}"
        out.append(x)
    path.write_text("".join(json.dumps(x) + "\n" for x in out))
    (d / "teacher.jsonl.settings.json").write_text(json.dumps(settings or teacher_settings_for(tasks, n)))
    return path


NEBIUS_MODEL = "nvidia/Nemotron-3_5-Lightning"
LIGHTNING = "nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16"
LIGHTNING_REVISION = "a9904d24bcc1d289a1950fa9d2b978c47cf903b9"
NEBIUS_TOKENIZER_SHA256 = "623c34567aebb18582765289fbe23d901c62704d6518d71866e0e58db892b5b7"


def nebius_settings_for(tasks="hand-train", n=1, **over):
    """An accepted.jsonl sidecar as chip/nebius_lightning.py writes it (origin base-nebius)."""
    t = load_taskset(tasks)
    return {"origin": "base-nebius", "api": "nebius", "endpoint": "/v1/completions", "model": NEBIUS_MODEL,
            "quantization": "bf16", "tokenizer_model": LIGHTNING, "tokenizer_revision": LIGHTNING_REVISION,
            "tokenizer_sha256": NEBIUS_TOKENIZER_SHA256, "taskset": t.name, "role": t.role,
            "taskset_digest": t.digest, "prompt_version": PROMPT_VERSION, "tasks": t.ids, "n": n, "seed": RUN_SEED,
            "seed_derivation": SEED_DERIVATION, "temperature": 1.0, "top_p": 0.95, "max_tokens": 32768,
            "thinking": "on", "chat_template_kwargs": {"enable_thinking": True}, "prompt_form": "ids",
            "token_ids": "required for export", "end_of_turn_ids": [2, 11], **over}


def nebius_record(task, reasoning, answer, prompt_ids, completion_ids, index=0, **over):
    """An exact base-nebius record (chip/nebius_lightning.py record_of, rebuild status exact)."""
    emitted = f"{reasoning}</think>{answer}"
    where = {"task_dir": f"tasks/{task}", "spec_sha256": meta(task)["sha256"]["spec.md"]} if "spec_sha256" not in over \
        else {}
    return {"task": task, **where,
            "completion_id": f"{task}/{NEBIUS_MODEL}/s{index}", "source": f"model:{NEBIUS_MODEL}",
            "sample_index": index, "request_seed": request_seed(RUN_SEED, task, index), "provider": "nebius",
            "prompt_token_ids": prompt_ids, "emitted_tokenizer_sha256": NEBIUS_TOKENIZER_SHA256,
            "finish_reason": "stop", "usage": {"prompt_tokens": len(prompt_ids),
                                               "completion_tokens": len(completion_ids), "cost": 0.001},
            "message": {"role": "assistant", "content": answer, "reasoning": reasoning}, "stop_reason": None,
            "served_model": NEBIUS_MODEL, "emitted_text": emitted,
            "rebuild": {"status": "exact", "reason": None, "token_check": "ids"}, "id_sources": ["token_ids"],
            "completion_token_ids": completion_ids, "emitted_canonical": True, **over}


def write_nebius_run(lines, tasks="hand-train", n=1, settings=None) -> Path:
    d = Path(tempfile.mkdtemp())
    path = d / "accepted.jsonl"
    path.write_text("".join(json.dumps(x) + "\n" for x in lines))
    (d / "accepted.jsonl.settings.json").write_text(json.dumps(settings or nebius_settings_for(tasks, n)))
    return path
