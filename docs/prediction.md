# Reproducing the physics prediction track

The `fusion-v1` track evaluates a single independent prediction for each frozen observation. The runner sends exactly two messages, the English system instructions and one serialized public payload. Each question starts with an empty conversational history. No simulator, control client or physics solver is required.

## Model comparison

The [Track II results](https://xinzhuai-opensource.github.io/FUABench/#prediction-results) compare GPT at Ultra, Max and xhigh, DeepSeek at low, high and max, and three supervised methods. The panel contains 1,400 questions from 451 MAST discharges plus 74 DCON, 81 GPEC and 40 JOREK questions. The [paired case studies](https://xinzhuai-opensource.github.io/FUABench/#case-studies) show two selected examples per task. Each plot identifies the quantity and unit. The animated task icons are schematic.

- [Task scores](track2-scores.csv) contains ten rows per configuration. Each row reports the question count, number of valid answers and calibrated task score. Average the ten scores equally and compute differences before rounding. Invalid responses incur a penalty. A zero component score includes predictions at or below its baseline.
- [Learning curves](track2-learning.csv) contains six training sizes for each supervised method and task. Each point pools predictions from five held-out folds. The first five sizes report the mean and standard deviation over three subsampling seeds. The full training pool is evaluated once, so its standard deviation is blank. The last point matches the corresponding task score within reporting precision.

The supervised comparison uses linear regression or classification models, LightGBM and a multilayer perceptron trained on features from the same observation inputs. Each fold holds out entire MAST discharges for E01–E07, equilibrium families for S01–S02 and parameter combinations for S03. Training pools can include groups outside the evaluation panel. The CSV files report evaluation results. The prediction runner below evaluates language models and does not train these supervised models.

## Published P0 results

The extended P0 table adds GPT-6.3 medium. The other six settings share identical questions, task scores, scoring rules and valid response counts across both tables. The comparison reports valid answers as counts. The P0 leaderboard reports the unweighted mean of ten per-task coverage percentages. For example, GPT Max has 1,594 valid answers across 1,595 questions. Its single invalid answer falls in S02, which has 81 questions. Its mean task coverage is `(9 + 80/81) / 10 = 99.88%` after rounding.

The [Prediction explorer](https://xinzhuai-opensource.github.io/FUABench/#p0-results) includes the complete 10 × 7 score table and 100 selected comparisons. The [machine-readable results](prediction-results.csv) give the core count, calibrated score, response coverage and signed skill for each task and model setting. Each setting was evaluated on all 1,595 questions. Average the ten task scores with equal weights to recover the leaderboard mean. Invalid responses reduce coverage. The selected examples illustrate individual predictions and cannot reproduce the leaderboard by themselves.

E01–E07 use experimental observations. S01, S02 and S03 use DCON, GPEC and JOREK respectively. Use the task IDs and question IDs from this revision together, including in answer files. Older simulation panels numbered these three tasks one position higher. The new prefixes preserve the question suffixes, reference values and scoring rules. Keep each panel with its corresponding scorer when comparing archived runs.

## Questions and metrics

The [bundled core panel](../data/fusion-v7/panels/core/summary.json) contains 1,595 questions. The optional full collection is distributed separately.

| ID | Observation and requested output | Main direct metric | Core | Full |
| --- | --- | --- | ---: | ---: |
| E01 | Infer cumulative disruption risk at 10, 20, 50 and 100 ms and conditional time to disruption from 100 ms of MAST measurements | Macro average precision across horizons | 200 | 588 |
| E02 | Reconstruct the boundary, magnetic axis and equilibrium shape from 5 ms of magnetic diagnostics, coil currents and geometry | Grouped normalized RMSE | 200 | 2,400 |
| E03 | Predict current and equilibrium 25 ms ahead from a 5 ms history and prescribed actuators | Grouped normalized RMSE | 200 | 2,239 |
| E04 | Forecast electron or ion profiles over 50 ms given history, references, heating and gas inputs | Normalized RMSE by profile variant | 200 | 2,914 |
| E05 | Recover missing waveforms, profiles and flux from a masked 50 ms window | Normalized RMSE by target | 200 | 1,000 |
| E06 | Classify L/H confinement using causal discharge context and a central 10 ms D-alpha waveform | Macro F1 | 200 | 1,000 |
| E07 | Determine whether the central window contains an ELM | Macro F1 | 200 | 1,000 |
| S01 | Predict DCON stability, potential energy change and a complex mode from a synthetic equilibrium and wall conditions | Macro F1 for stability | 74 | 200 |
| S02 | Predict the GPEC response to signed coil currents | Relative L2 for sampled magnetic perturbations | 81 | 200 |
| S03 | Forecast JOREK tearing-mode fields, energies and growth rate on a fixed mesh | Relative L2 averaged over frames and fields | 40 | 200 |

Higher average precision and F1 indicate better predictions. Lower error metrics indicate better predictions. Each task has its own score. The runner reports time-to-disruption and growth-rate errors separately and computes phase-invariant mode overlap for S01.

## 1. Preview and export without a model

Run the [quick start](../README.md#quick-start) first. The `suite` command remains an alias for `prediction`. YAML selects cases and models. Only explicit command-line flags can authorize execution, supply paths or increase the request budget.

```bash
python -I scripts/plasma_bench.py prediction --config configs/fusion-smoke.yaml --brief
python -I scripts/plasma_bench.py prediction --config configs/fusion.yaml --brief
python -I scripts/plasma_bench.py prediction --config configs/fusion.yaml --panel pilot --brief --export-dir artifacts/pilot-questions
python -I scripts/plasma_bench.py prediction --config configs/fusion.yaml --panel matched --tasks S01 --brief
python -I scripts/plasma_bench.py prediction --config configs/fusion.yaml --panel ablation --tasks E03 E04 --brief
```

| Selection | Cases | Maximum requests with the supplied configuration |
| --- | ---: | ---: |
| [Smoke](../configs/fusion-smoke.yaml), one per core task | 10 | 10 |
| [Core](../configs/fusion.yaml), two models | 1,595 | 3,190 |
| Pilot, two models | 100 | 200 |
| Matched, S01 only | 74 | 148 |
| Ablation, E03 and E04 | 20 | 40 |

The offline export creates a new directory.

- `questions.jsonl` contains an index, `system` and `payload`. Send only `system` and `payload` to a model.
- `private-answers.jsonl` associates each index with evaluator metadata and the target. Keep it out of model context.
- `plan.json` records the selection, counts and software fingerprints.

The [loader](../src/plasma_bench/fusion/cases.py) checks question and target IDs, schemas, answer keys and the S03 mesh digest. It inserts the verified mesh into `static_mesh`. The public payload omits identifying and grading fields such as `shot`, `family`, `target`, `file`, `mask` and `cut_ms`. Keep the model working directory separate from the repository because the release includes evaluator labels.

### Answer contract

The system message prohibits tools, code execution, calculators and web searches. Read the units, axes and time coordinates supplied in each question. Experimental windows use milliseconds relative to the cut. JOREK uses seconds from the solver start. Input nulls represent missing measurements.

Return one JSON object with the exact keys in `query`. Return indexed values as a flat list in the given zero-based tuple order and complex values as `[real, imaginary]`. Return scalars directly. Numeric values must be finite. Duplicate fields, extra keys, prose and Markdown invalidate the answer. Prescribed actuator replay is part of the recorded observation and stays fixed.

## 2. Execute a study

Use a compatible Chat Completions service with access to the requested model IDs. In Bash, supply the HTTPS service root ending in `/v1` and the evaluator key. The client appends `/chat/completions`. Avoid embedding secrets in shared files or shell history.

```bash
read -r -p 'Chat Completions API root ending in /v1 > ' PLASMA_BASE_URL
read -r -s -p 'API key > ' PLASMA_API_KEY
printf '\n'
export PLASMA_BASE_URL PLASMA_API_KEY
```

The commands with `--execute` below **can incur charges**. Start with the smoke selection. Its default effort uses the gateway's non-streaming defaults. The core configuration uses streaming max-effort requests with a 32,768-token output limit. Confirm that the endpoint supports each setting. Model aliases are service dependent.

```bash
python -I scripts/plasma_bench.py prediction --config configs/fusion-smoke.yaml --execute --max-requests 10 --output-dir artifacts/prediction-smoke
python -I scripts/plasma_bench.py report artifacts/prediction-smoke
python -I scripts/plasma_bench.py prediction --config configs/fusion.yaml --execute --max-requests 3190 --output-dir artifacts/prediction-core
python -I scripts/plasma_bench.py report artifacts/prediction-core
```

Explicit options override YAML. For example, add `--models my-model --efforts default --tasks E06 --panel pilot` to select ten classification questions for one model. The seed controls question order and subset selection. It is never sent as a sampling seed. The runner alternates model order across matched cases and permits one active request.

The request cap must cover all selected cases across seeds, multiplied by the counts of models, efforts, replicates and allowed attempts per job. Each attempt includes one initial request or a configured transient transport retry. The supplied configurations use zero retries. A malformed answer counts as invalid. A terminal transport failure is recorded and stops the study.

To resume a stopped prediction study, repeat its execution command with `--resume`. The runner checks the roster, endpoint digest, code version, settings and data digests. It skips recorded outcomes, including recorded transport failures. It declines to replay a request whose delivery is uncertain. `report` rebuilds the analysis offline from a closed set of run records.

## 3. Read direct metrics and calibrated scores

The [direct analysis](../src/plasma_bench/fusion/metrics.py) uses valid responses. In `analysis.json`, read scores with the valid fraction and the number of valid pairs. Pairwise differences use cases where both models returned a valid answer. E04 and E05 include per-variant tables. For E04, report the electron and ion variants separately. With training scales supplied, the direct runner's top-level E04 normalized score uses the electron pair. Use the ion row for `ti` and `vi`. For E02–E05, the runner averages valid point errors within each window, averages window MSE within a group, takes the square root and averages group RMSE. Supply a frozen training-set scale file with `--scales path/to/train-rms.json` for normalized metrics. Use a mapping from target names without the `y__` prefix to positive RMS values in source units. Never fit scales on the test panel. Missing scales yield a null normalized score and an explicit `missing_scales` list. Raw errors remain available. Class or horizon metrics can be undefined on a small subset.

The [standalone FusionBench-v7 scorer](../data/fusion-v7/README.md) reports a separate baseline-calibrated score from 0 to 100 per task. It accounts for missing and invalid submissions. Use the exact panel and task selection that generated the answers. For example, after the full core study above, export each model's valid predictions and score the two files together.

```bash
python -I scripts/plasma_bench.py submission artifacts/prediction-core --model gpt-6.3-astra --output artifacts/core-a.jsonl
python -I scripts/plasma_bench.py submission artifacts/prediction-core --model deepseek-flash --output artifacts/core-b.jsonl
python data/fusion-v7/score.py artifacts/core-a.jsonl artifacts/core-b.jsonl --panel core
```

Use `--effort`, `--seed` and the zero-based `--replicate` to disambiguate multiple conditions. Only frozen-panel results have a scorer ID. The scorer treats omitted cases as missing, so a smoke subset cannot represent a full panel. Keep the calibrated scale separate from direct metrics. Questions from the same discharge or parent equilibrium can be correlated. S03 has just one parent equilibrium.

## External inputs

Use `--data-dir /path/to/FusionBench-v7 --panel full` for a compatible external full pack with `questions/`, `private/` and `assets/`. The full design has 11,741 questions and up to 23,482 requests with the two-model configuration. The bundled data cover the four panels listed above.

The loader also supports source NPZ manifests (`experimental.json` and `simulated.json`) and confirmed TEEM labels via `--edge-dir`. The latter takes precedence for E06 and E07 and requires paired `questions.jsonl` and `answers.jsonl` with unique task and ID pairs. Edge exports can use a different ELM query, including peak localization. State the source and query type in any comparison. The `--points` setting applies to NPZ sampling only, with a default of eight and a range of 4–32.
