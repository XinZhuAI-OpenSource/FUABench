# Verification and provenance

Use a new directory or a clean checkout. The source is run directly from `src/`. The scripts put that checkout on the import path, so an unrelated installed package cannot select a different benchmark.

## Offline verification

From the repository root, activate the environment created in the [quick start](../README.md#quick-start) and run the following commands.

```bash
python --version
python -m pip check
python -m pytest -q
(cd data/fusion-v7 && sha256sum --check SHA256SUMS)
python -I scripts/plasma_bench.py prediction --config configs/fusion.yaml --brief
python -I scripts/plasma_bench.py control plan --brief
```

| Check | Expected result |
| --- | --- |
| Bundled data | 51 JSON or JSONL files match their digests |
| Default prediction plan | 1,595 questions, 3,190 maximum requests, no pending task |
| Default control plan | 576 episodes, 144 per task, 139,536 maximum decisions |
| Control clients | 360 Codex CLI episodes and 216 DeepSeek Harness episodes |
| Control seed sets | 192 episodes each for `seed01`, `seed02` and `seed03` |
| Control instructions | 24 opening messages and six observation descriptions |
| Standard test suite | Offline tests pass. One optional native-client test is skipped unless enabled. |

The test suite covers the client exchange, duplicate and stale submissions, voltage bounds, actuator and sensor delays, truth-based scores, truncated blocks, token cutoffs, simulator cleanup, question alignment, attachment validation, offline export, request budgets and prediction recovery. Its synthetic fixtures exercise the implementation. They are excluded from benchmark results.

The default development dependency set is in [requirements-dev.txt](../requirements-dev.txt). For the tested Linux Python 3.12 environment, use [requirements-repro.txt](../requirements-repro.txt). Install the DeepSeek dependencies separately as described in the [control guide](control.md#3-install-a-client).

## Optional native checks

After installing both clients and setting PATH and `FUABENCH_DSH_DIR`, enable the additional integration test.

```bash
FUABENCH_CLIENT_TESTS=1 python -m pytest -q tests/control/test_clients.py
```

This checks the Codex CLI version and sandbox and initializes the DeepSeek SDK. A local, synthetic Messages stream exercises the DeepSeek runtime, the read-only Python client, observation delivery and terminal response. The test uses no hosted model, real key or Docker image. For the separate, model-free simulator tests, follow [the HFM checks](control.md#2-verify-the-simulator).

## Freeze the selection

Before running a study, save the revision and expanded plan. If you received an archive, retain its SHA-256 digest in place of the Git revision.

```bash
mkdir -p artifacts/provenance
git rev-parse HEAD > artifacts/provenance/revision.txt
python -m pip freeze > artifacts/provenance/python-packages.txt
python -I scripts/plasma_bench.py control plan > artifacts/provenance/control-plan.json
python -I scripts/plasma_bench.py prediction --config configs/fusion.yaml --brief > artifacts/provenance/prediction-plan.json
```

A Git revision identifies the committed snapshot. The runtime SHA-256 value also covers the Python sources and entry points in the working tree. Use the same data, revision, dependencies, simulator image, client versions, settings and case selection when comparing runs. Compare prompt hashes and seeds before analyzing results. Model service updates, nondeterministic decoding and client state can change answers and trajectories even under the same conditions.

## Review local records

| Track | Main records | Offline verification |
| --- | --- | --- |
| Prediction | `study.json`, `progress.json`, per-job request counters, decisions, targets and `analysis.json` | `python -I scripts/plasma_bench.py report artifacts/prediction-core` |
| Control | Study roster, session prompt, status, events, client metadata and one private simulator journal per episode | `python -I scripts/plasma_bench.py control report artifacts/control-study` |

Control journals include reset and step measurements, truth, requested and applied voltages, scores and a summary. The client receives only public instructions, measurements, known references, prior requests, bounds and the current session state. Each decision has a unique revision. DeepSeek usage comes from completed or interrupted provider streams. Codex usage comes from reported CLI events. The verifier keeps missing counters unknown. Token units and cache accounting can differ by service.

Keep evaluation directories private. They can contain answer keys, simulator truth, model submissions and session metadata. Review every file intended for distribution. Publish the exact task schema, software versions, simulator digest, panel selection, denominators, failure counts and any deviations alongside study results.
