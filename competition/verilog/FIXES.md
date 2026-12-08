# Evaluation fixes

- The scorer checks the settings against the complete ordered held-out list in `splits.json` and requires a positive integer sample count. It validates each record's task and zero-based `sample_index` before grading. Duplicate or invalid slots reject the run. Absent slots contribute zero passes and zero compiles to the full denominator.
- `python3 -m eval.run_eval --model "$MODEL" --seed "$SEED"` samples and scores a checkpoint in one invocation. Add `--base-url` to use an existing server. The scorer requires `iverilog` and `vvp` on PATH. All three training configs use paths relative to the recipe checkout.
- Regression tests cover incomplete split declarations, duplicate passes, unknown tasks, invalid indices and sample counts, sparse returns, request failures, seed propagation over HTTP, server startup and cleanup with a mocked vLLM process, missing simulator tools, and portable config paths.
- At the competition snapshot `db5cca3` in the Halo checkout, none of the image definitions declares Icarus Verilog. The README links the upstream Dockerfiles and the judging instructions.

**UNVERIFIED** — Real Lightning serving with vLLM 0.32.0, its reasoning switch and tokenizer behavior, calibration, GPU training, checkpoint export/reload, and base versus trained scores across three seeds. The installed contents of the published Halo images were also not tested.
