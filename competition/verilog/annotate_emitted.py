#!/usr/bin/env python3
"""Add to each thinking-on base record the text its model emitted, decoded from its sampled ids with the Lightning
tokenizer, for build_sft_rows.py --thinking on.

vLLM's reasoning parser drops whitespace around </think>, so a row rebuilt from its reasoning and content fields is
not always the turn the model emitted. Each record with completion_token_ids gains
    emitted_text        the decoded completion ids, the final end-of-turn id left out, special tokens kept
    emitted_canonical   whether encoding that text gives back exactly those ids (Halo re-tokenizes a row's text, so
                        a row can train the sampled ids only when they are the text's canonical encoding)
    emitted_tokenizer_sha256  the sha256 of the tokenizer.json used
The settings sidecar is copied unchanged. Needs the tokenizers package and tokenizer.json at the sampled revision
(Halo's image has both; a venv with tokenizers and the file from the hub serves too):
    python3 annotate_emitted.py --tokenizer <tokenizer.json> --completions <in>.jsonl --out <out>.jsonl
"""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from tokenizers import Tokenizer

END_OF_TURN = "<|im_end|>"


def annotate(record: dict, tokenizer: Tokenizer, end_of_turn: int, tokenizer_sha256: str) -> dict:
    ids = record.get("completion_token_ids")
    if not isinstance(ids, list) or not ids:
        return record
    ids = ids[:-1] if ids[-1] == end_of_turn else ids
    text = tokenizer.decode(ids, skip_special_tokens=False)
    canonical = tokenizer.encode(text, add_special_tokens=False).ids == ids
    return {**record, "emitted_text": text, "emitted_canonical": canonical, "emitted_tokenizer_sha256": tokenizer_sha256}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tokenizer", required=True, type=Path, help="tokenizer.json at the sampled model revision")
    ap.add_argument("--completions", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    if a.out.resolve() == a.completions.resolve():
        raise SystemExit("--out is the input; choose another path")
    tokenizer = Tokenizer.from_file(str(a.tokenizer))
    end_of_turn = tokenizer.token_to_id(END_OF_TURN)
    if end_of_turn is None:
        raise SystemExit(f"{a.tokenizer} has no {END_OF_TURN} token: not the Lightning tokenizer")
    sha = hashlib.sha256(a.tokenizer.read_bytes()).hexdigest()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    counts = {"records": 0, "annotated": 0, "canonical": 0}
    with a.completions.open() as f, a.out.open("w") as g:
        for line in f:
            if not line.strip():
                continue
            record = annotate(json.loads(line), tokenizer, end_of_turn, sha)
            counts["records"] += 1
            counts["annotated"] += "emitted_text" in record
            counts["canonical"] += bool(record.get("emitted_canonical"))
            g.write(json.dumps(record, ensure_ascii=False) + "\n")
    shutil.copyfile(str(a.completions) + ".settings.json", str(a.out) + ".settings.json")
    print(json.dumps({**counts, "tokenizer_sha256": sha}))


if __name__ == "__main__":
    main()
