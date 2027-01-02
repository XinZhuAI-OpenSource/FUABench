# FUABench

**[Official website](https://xinzhuai-opensource.github.io/FUABench/)** · [Chinese version](https://xinzhuai-opensource.github.io/FUABench/?lang=zh) · [Control](https://xinzhuai-opensource.github.io/FUABench/#control) · [Prediction](https://xinzhuai-opensource.github.io/FUABench/#prediction) · [Control paper on arXiv](http://arxiv.org/abs/2612.49909)

FUABench evaluates two capabilities of large language models in fusion physics. In **control**, a model uses feedback from an EXL-50U plasma simulator to choose voltages for seven control channels. In **prediction**, a model answers a physics question from a fixed observation.

| Track | Public tasks | Reproduction unit | Start here |
| --- | --- | --- | --- |
| I · Plasma control (`control-v1`) | T1–T4 | 576 scheduled episodes, 144 per task | [Control guide](docs/control.md) |
| II · Physics prediction (`fusion-v1`) | E01–E07, S01–S03 | 1,595 core questions with evaluator targets and a standalone scorer | [Prediction guide](docs/prediction.md) |

> **Simulator access**
>
> To reproduce the plasma control experiments or test your own model, please email [yuewang@bza.edu.cn](mailto:yuewang@bza.edu.cn?subject=FUABench%20simulator%20access) for access instructions. ENN Fusion developed the HFM simulator and provides it separately. Access is subject to the provider’s permission.

## Track I · Plasma control

[**FUABench: Benchmarking LLM Agents for Direct Tokamak Plasma Control**](http://arxiv.org/abs/2612.49909) · Yuanpan Zhu et al. · arXiv:2612.49909 (2026)

The [episode gallery](https://xinzhuai-opensource.github.io/FUABench/#gallery) covers 432 main episodes and 144 additional GPT A1 episodes under Half and Zero measurement conditions. Select a task diagram or use **Filter episodes** to search by agent, protocol, effort, measurement profile, initial equilibrium, seed set or outcome. **View in gallery** keeps the selected order. The [detailed player](https://xinzhuai-opensource.github.io/FUABench/#replay) shows the plasma boundary, individual targets and seven voltage requests at 1 ms intervals. One episode has only an initial state.

See the [control method](https://xinzhuai-opensource.github.io/FUABench/#method) and [control results](https://xinzhuai-opensource.github.io/FUABench/#results). The arXiv preprint covers the control track.

### Four control tasks

The [experimental setup](http://arxiv.org/abs/2612.49909) in §4.1 identifies the four initial equilibria. The sample time is measured from the start of the original EXL-50U discharge. The [initial equilibrium selector](https://xinzhuai-opensource.github.io/FUABench/#replay) links each snapshot to its episodes. The last three columns give the numerical seeds passed to HFM for each equilibrium.

| Initial equilibrium | EXL-50U shot | Sample time | HFM identifier | Tasks | seed01 | seed02 | seed03 |
| --- | ---: | ---: | --- | --- | ---: | ---: | ---: |
| I1 | 21747 | 300 ms | `21747_lin` | T1–T3 | 20201 | 20202 | 20203 |
| I2 | 23372 | 300 ms | `23372` | T1–T3 | 20101 | 20102 | 20103 |
| I3 | 21311 | 150 ms | `21311_150` | T4 | 30101 | 30102 | 30103 |
| I4 | 21316 | 150 ms | `21316_150` | T4 | 30201 | 30202 | 30203 |

| ID | Objective | Initial equilibria | Steps | Z stabilization |
| --- | --- | --- | ---: | --- |
| T1 | Regulate magnetic-axis radius R, vertical position Z and plasma current Ip | I1, I2 | 400 | Model via VS |
| T2 | Maintain a divertor configuration by tracking Ip, Rmin, Rmax and elongation | I1, I2 | 400 | Internal PID |
| T3 | Reach and maintain an XPT configuration with four valid X-points and three scalar targets | I1, I2 | 400 | Internal PID |
| T4 | Track time-varying Ip, Rmin, Rmax and elongation through a ramp and flat-top | I3, I4 | 350 | Internal PID |

The simulation clock spans 0–400 ms for T1–T3 and 150–500 ms for T4. Each step represents 1 ms. The simulator waits for each decision. These experiments measure tracking in simulation and make no claim about real-time operation. Use the schema and task ID together when exchanging records.

## Track II · Physics prediction

The [paired cases](https://xinzhuai-opensource.github.io/FUABench/#case-studies) illustrate seven tasks from 451 MAST discharges and three simulation tasks from DCON, GPEC and JOREK. Select any task diagram to compare two examples, including reference values and predictions from GPT Max and LightGBM.

The [model comparison](https://xinzhuai-opensource.github.io/FUABench/#prediction-results) reports six zero-shot language model settings and three supervised methods. Across ten equally weighted tasks, GPT Max scores 54.42 and LightGBM scores 48.91. GPT Max exceeds all three supervised methods on five tasks. See the [90 task scores](docs/track2-scores.csv), [180 learning-curve measurements](docs/track2-learning.csv) and [evaluation details](docs/prediction.md#model-comparison).

### Extended P0 leaderboard

The six shared settings have identical task scores in both tables. The extended table also includes GPT-6.3 medium.

The [interactive P0 leaderboard](https://xinzhuai-opensource.github.io/FUABench/#p0-results) compares seven model and reasoning-effort settings across all **1,595 core questions**. Each mean gives equal weight to the ten tasks. Coverage measures the fraction of responses that pass validation within each task, averaged over tasks.

| Setting | Mean score / 100 | Mean coverage |
| --- | ---: | ---: |
| GPT-6.3 max | 54.42 | 99.88% |
| GPT-6.3 ultra | 53.70 | 99.73% |
| GPT-6.3 xhigh | 52.73 | 99.95% |
| GPT-6.3 medium | 39.32 | 99.51% |
| DeepSeek max | 9.21 | 91.85% |
| DeepSeek high | 8.80 | 91.62% |
| DeepSeek low | 8.64 | 91.83% |

[Download all 70 task scores](docs/prediction-results.csv) or [inspect the 100 selected examples](https://xinzhuai-opensource.github.io/FUABench/#prediction-examples). Each task has three strong, four typical and three weak examples selected by GPT-6.3 max performance. The same examples are shown for all seven settings. The leaderboard uses the full panel.

## Quick start

Use a Linux x86-64 host with Python 3.12. After cloning and installing dependencies, both previews and the tests run offline. They require no simulator, client login or model key.

```bash
git clone https://github.com/XinZhuAI-OpenSource/FUABench.git
cd FUABench
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-repro.txt
python -I scripts/plasma_bench.py control plan --brief
python -I scripts/plasma_bench.py prediction --config configs/fusion-smoke.yaml --brief
python -m pytest -q
```

For the code accompanying the control paper, check out `release/fuabench-control-prediction`. If you downloaded a source archive, start with the virtual environment step in its top-level directory.

Both previews return `mode=plan_only`. The prediction preview selects one question from each of ten tasks. The control preview covers 360 Codex CLI episodes and 216 DeepSeek Harness episodes, with up to 139,536 decisions. These counts describe the study design. Report completed episodes and measured performance separately. See the [control run instructions](docs/control.md#4-run-an-episode-or-a-study) to run all 576 episodes or select a subset.

### Inspect an example

```bash
python -I scripts/plasma_bench.py prediction --config configs/fusion-smoke.yaml --export-dir artifacts/questions --brief
python -I scripts/plasma_bench.py control prompt --task T3 --equilibrium I1 --strategy A1
python -I scripts/plasma_bench.py control plan --client deepseek-harness --task T4 --effort high --brief
```

The first command creates a blind question file and a separate answer key. Keep the key on the evaluator side. The second prints the exact X-point control assignment. The third selects 18 scheduled ramp episodes.

## What a full reproduction needs

- **Control** requires a Linux Docker engine, an authorized local copy of HFM competition-v0.3, an isolated client and authorized model access. Follow the [simulator setup and verification steps](docs/control.md#2-verify-the-simulator) before running an episode. Simulator images, account credentials and private conversation logs are excluded.
- **Prediction** ships with [four question panels, evaluator labels and a calibrated scorer](data/fusion-v7/README.md). Running models requires access to a compatible Chat Completions service. The optional full panel and external training scales are separate inputs.
- **Cost** depends on the selected models, context lengths and number of calls. Commands that start model evaluation require `--execute`. Preview the selection first.

## Repository map

| Location | Contents |
| --- | --- |
| [configs](configs/) | Prediction study and smoke selections |
| [data/fusion-v7](data/fusion-v7/) | Frozen panels, mesh asset, validation metadata and independent scoring tools |
| [src/plasma_bench/fusion](src/plasma_bench/fusion/) | Question loading, direct prediction, metering and metrics |
| [src/plasma_bench/hfm](src/plasma_bench/hfm/) | Fixed-target tasks, simulator transport and journals |
| [src/plasma_bench/ramp](src/plasma_bench/ramp/) | T4 references, power supplies and phase scores |
| [src/plasma_harness](src/plasma_harness/) | Study roster, prompts, client isolation and offline verification |
| [tests](tests/) | Protocol, scoring, client and data integrity tests |

Use [the verification guide](docs/verification.md) to check a fresh checkout, inspect the exact experiment settings and record the software and data versions used for a run.
