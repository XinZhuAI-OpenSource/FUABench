# FusionBench-v7 panel package

This directory contains frozen English questions, evaluator targets, a shared static mesh and a NumPy-based offline scorer. See the [prediction guide](../../docs/prediction.md) for the model interface and direct metrics.

| Panel | Questions | Selection |
| --- | ---: | --- |
| [core](panels/core/) | 1,595 | Ten tasks. See [counts and group structure](panels/core/summary.json). |
| [pilot](panels/pilot/) | 100 | Ten questions for each task |
| [matched](panels/matched/) | 74 | S01 with 37 stable and 37 unstable cases |
| [ablation](panels/ablation/) | 20 | E03 and E04 without actuator replay |

## Core composition

| Task | Questions | Independent groups | Details |
| --- | ---: | ---: | --- |
| E01 | 200 | 200 discharges | Balanced disruption outcomes, with a locked-mode proxy |
| E02 | 200 | 200 discharges | Equilibrium reconstruction without a flux-grid output |
| E03 | 200 | 200 discharges | Conditional evolution under 25 ms actuator replay |
| E04 | 200 | 200 discharges | 120 electron and 80 ion profile questions |
| E05 | 200 | 200 discharges | 67 channel, 67 gap and 66 group masks |
| E06 | 200 | 100 discharges | 136 L-mode and 64 H-mode windows |
| E07 | 200 | 100 discharges | 152 negative and 48 positive ELM windows |
| S01 | 74 | 46 parent equilibria | Matched DCON stability cases |
| S02 | 81 | 43 parent equilibria | Toroidal mode numbers 1, 2 and 3 with 46, 27 and 8 cases |
| S03 | 40 | 1 parent equilibrium | JOREK tearing-mode evolution stratified by resistivity and viscosity |

## Files and isolation

Each panel has corresponding `questions/<task>.jsonl` and `private/<task>.jsonl` files. The word `private` marks evaluator-only content inside this distributed package. Keep those files, IDs, metadata and baselines out of the model context. Supply only the system text and question payload. For S03, [the shared mesh](assets/tear_circ_199.json) must pass its SHA-256 check before inline use. FUABench handles this automatically. The [standalone helper](sim_upgrade.py) also supports inlining.

The [counts](counts.json), [validation records](validation.json) and [independent controls](independent-controls.json) include metadata for the separate full collection. Use the core summary for the bundled default. [SHA256SUMS](SHA256SUMS) covers the bundled data and asset files.

## Calibrated scoring

Run from the repository root after installing the Python dependencies. Each submission is JSON Lines with exactly two string fields per row. Use the original panel ID and the raw JSON answer encoded as a string. The following line illustrates the format.

```json
{"id":"example-id","response":"{\"mode\":\"L\"}"}
```

Replace the example ID with a real panel ID. A row can appear at most once. Unknown IDs are rejected. Missing or invalid predictions reduce coverage. To build files from a completed FUABench run, follow the [submission instructions](../../docs/prediction.md#3-read-direct-metrics-and-calibrated-scores).

```bash
python data/fusion-v7/score.py answers.jsonl --panel core
python data/fusion-v7/score.py pilot-a.jsonl pilot-b.jsonl --panel pilot
python data/fusion-v7/score.py matched.jsonl --panel matched --tasks S01
python data/fusion-v7/score.py ablation.jsonl --panel ablation --tasks E03 E04
```

The [scorer](score.py) checks question and answer alignment, constructs [baseline predictions](baselines.py) and applies [task-specific grading](grade.py). Results include the panel digest, question and group counts, coverage, invalid responses, calibrated score, signed skill and component weights. With two files, the paired difference is the first score minus the second. Read each task separately.
