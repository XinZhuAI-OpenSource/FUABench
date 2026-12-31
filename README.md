# FUABench

- **Official website** · [https://xinzhuai-opensource.github.io/FUABench/](https://xinzhuai-opensource.github.io/FUABench/)

FUABench evaluates two capabilities of large language models in fusion physics. In **prediction**, a model answers a question from a fixed observation. In **control**, it uses feedback from an EXL-50U plasma simulator to choose voltages for seven control channels.

| Track | Public tasks | Reproduction unit | Start here |
| --- | --- | --- | --- |
| Physics prediction (`fusion-v1`) | E01–E07, S02–S04 | 1,595 core questions with evaluator targets and a standalone scorer | [Prediction guide](docs/prediction.md) |
| Plasma control (`control-v1`) | T1–T4 | 576 scheduled episodes, 144 per task | [Control guide](docs/control.md) |

> **Simulator access**
>
> To reproduce the plasma control experiments or test your own model, please email [yuewang@bza.edu.cn](mailto:yuewang@bza.edu.cn?subject=FUABench%20simulator%20access) for access instructions. ENN Fusion developed the HFM simulator and provides it separately. Access is subject to the provider’s permission.

## Papers

| Track | Paper |
| --- | --- |
| Control | [FUABench: Benchmarking LLM Agents for Direct Tokamak Plasma Control](FUABench.pdf) (PDF) |

## Quick start

Use a Linux x86-64 host with Python 3.12. After cloning and installing dependencies, both previews and the tests run offline. They require no simulator, client login or model key.

```bash
git clone https://github.com/XinZhuAI-OpenSource/FUABench.git
cd FUABench
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-repro.txt
python -I scripts/plasma_bench.py prediction --config configs/fusion-smoke.yaml --brief
python -I scripts/plasma_bench.py control plan --brief
python -m pytest -q
```

For the code accompanying the control paper, check out `release/fuabench-control-prediction`. If you downloaded a source archive, start with the virtual environment step in its top-level directory.

Both previews return `mode=plan_only`. The prediction preview selects one question from each of ten tasks. The control preview covers 360 Codex CLI episodes and 216 DeepSeek Harness episodes, with up to 139,536 decisions. These counts describe the study design. Report completed episodes and measured performance separately. See the [control run instructions](docs/control.md#4-run-an-episode-or-a-study) to run all 576 episodes or select a subset.

### Inspect an example

```bash
python -I scripts/plasma_bench.py prediction --config configs/fusion-smoke.yaml --export-dir artifacts/questions --brief
python -I scripts/plasma_bench.py control prompt --task T3 --shot 21747_lin --strategy A1
python -I scripts/plasma_bench.py control plan --client deepseek-harness --task T4 --effort high --brief
```

The first command creates a blind question file and a separate answer key. Keep the key on the evaluator side. The second prints the exact X-point control assignment. The third selects 18 scheduled ramp episodes.

## Four control tasks

| ID | Objective | Shots | Steps | Z stabilization |
| --- | --- | --- | ---: | --- |
| T1 | Regulate magnetic-axis radius R, vertical position Z and plasma current Ip | 23372, 21747_lin | 400 | Model via VS |
| T2 | Maintain a divertor configuration by tracking Ip, Rmin, Rmax and elongation | 23372, 21747_lin | 400 | Internal PID |
| T3 | Reach and maintain an XPT configuration with four valid X-points and three scalar targets | 23372, 21747_lin | 400 | Internal PID |
| T4 | Track time-varying Ip, Rmin, Rmax and elongation through a ramp and flat-top | 21311_150, 21316_150 | 350 | Internal PID |

Each step represents 1 ms. The simulator waits for each decision. These experiments measure tracking in simulation and make no claim about real-time operation. Use the schema and task ID together when exchanging records.

## What a full reproduction needs

- **Prediction** ships with [four question panels, evaluator labels and a calibrated scorer](data/fusion-v7/README.md). Running models requires access to a compatible Chat Completions service. The optional full panel and external training scales are separate inputs.
- **Control** requires a Linux Docker engine, an authorized local copy of HFM competition-v0.3, an isolated client and authorized model access. Follow the [simulator setup and verification steps](docs/control.md#2-verify-the-simulator) before running an episode. Simulator images, account credentials and private conversation logs are excluded.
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
