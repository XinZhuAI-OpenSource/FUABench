# Reproducing plasma control

[Read the control paper on arXiv](http://arxiv.org/abs/2612.49909) for the task definitions, experimental design and reported results.

Use the [installation steps](../README.md#quick-start) first. Run commands from the repository root with the virtual environment active. The control track uses task schema `control-v1` and the EXL-50U HFM competition-v0.3 simulator. The simulator waits for each model response. Time spent waiting does not advance the plasma.

You can preview the study and inspect prompts offline. To run the simulator, follow the [access instructions](#request-simulator-access).

## 1. Inspect the study

```bash
python -I scripts/plasma_bench.py control plan --brief
python -I scripts/plasma_bench.py control plan --task T3 --shot 21747_lin --strategy A1 --client codex-cli
python -I scripts/plasma_bench.py control prompt --task T3 --shot 21747_lin --strategy A1
python -I scripts/plasma_bench.py control prompt --task T4 --profile half --observation
```

The short form `python -I scripts/plasma_harness.py plan --brief` uses the same implementation. A plan lists the client version, model label, effort, shot, seed, profile, decision schedule and prompt hashes. The [study definition](../src/plasma_harness/study.py) enumerates the following conditions.

| Client | Requested model | Reasoning efforts | Conditions | Episodes |
| --- | --- | --- | --- | ---: |
| Codex CLI 0.177.3 | `gpt-6.3-astra` | `ultra`, `max`, `xhigh` | High, A1, all seeds | 72 |
| Codex CLI 0.177.3 | `gpt-6.3-astra` | Same three | High, A2 and A3, all seeds | 144 |
| Codex CLI 0.177.3 | `gpt-6.3-astra` | Same three | Half and Zero, A1, all seeds | 144 |
| DeepSeek Harness 0.3.0rc2 | `deepseek-flash` | `max`, `high`, `low` | High, A1 through A3, all seeds | 216 |

The public plan has **576 episodes**. Each combination of client, effort, strategy and noise profile in the table uses all three seed sets. This gives 72 batches of eight episodes, with two shots per task in the order T2, T1, T4, T3. Each task has 144 episodes and each seed set has 192. All 360 Codex episodes use the standalone Codex CLI.

The runner executes episodes serially to keep simulator resource use bounded. Wall time includes simulator and client overhead.

### Initial equilibria and disturbance seeds

Use the labels from §4.1 and Table 1 of the [control paper](http://arxiv.org/abs/2612.49909). Each row identifies the physical discharge and its HFM initialization. Each column from `seed01` to `seed03` contains one of the three numerical environment seeds for that row.

| Initial equilibrium | EXL-50U shot | Sample time | HFM identifier | Tasks | seed01 | seed02 | seed03 |
| --- | ---: | ---: | --- | --- | ---: | ---: | ---: |
| I1 | 21747 | 300 ms | `21747_lin` | T1–T3 | 20201 | 20202 | 20203 |
| I2 | 23372 | 300 ms | `23372` | T1–T3 | 20101 | 20102 | 20103 |
| I3 | 21311 | 150 ms | `21311_150` | T4 | 30101 | 30102 | 30103 |
| I4 | 21316 | 150 ms | `21316_150` | T4 | 30201 | 30202 | 30203 |

**Two clocks.** The sample time is measured from the start of the original EXL-50U discharge. I1 and I2 use equilibria at 300 ms. I3 and I4 use equilibria at 150 ms. The simulation clock runs from 0 to 400 ms on T1–T3 and from 150 to 500 ms on T4. The gallery displays elapsed time from the start of each simulation, with zero at the initial state.

Plans and reports store the source discharge timestamp in `equilibrium_time_ms`. When reading an older record without that field, the verifier derives it from the verified shot. The control targets, step limits and numerical seed values remain unchanged.

The [interactive gallery](https://xinzhuai-opensource.github.io/FUABench/#gallery) displays the recorded boundary and true plasma current, with extra signals for the selected task. **Voltages** shows all seven requests. Use **Filter episodes** for a specific shot, seed set or outcome and **View in gallery** to keep the selection and order. The animated task icons are schematics. The gallery and replay use recorded samples.

Use either `--equilibrium I1` or `--shot 21747_lin` to select the same initialization. Omit both to keep all eligible initializations in a study plan. The roster and report retain both names, the paired seed label and the numerical seed. The following preview selects T3 from I1 with environment seed 20202.

```bash
python -I scripts/plasma_bench.py control plan --task T3 --equilibrium I1 --seed-set seed02
```

The CLI also accepts the original archive labels for earlier experiments. Renaming the seed sets preserves the underlying numbers, episode order and messages. Browse the [recorded control cases](https://xinzhuai-opensource.github.io/FUABench/#instrument) to compare the same initialization across settings.

A seed fixes the simulated disturbances for a shot. It does not determine model output. Model names are requested service identifiers. Record the actual service version, access date and any provider changes with your results.

## 2. Verify the simulator

### Request simulator access

To reproduce the control experiments or test a model with HFM, please email [yuewang@bza.edu.cn](mailto:yuewang@bza.edu.cn?subject=FUABench%20simulator%20access) for guidance. ENN Fusion developed HFM. The simulator provider controls access, and FUABench does not distribute the image.

### Check your local installation

Use a Linux x86-64 Docker host. Each episode runs in its own container with one CPU and a 6 GiB memory limit. Leave additional RAM for the operating system and client. The simulator may take several minutes to initialize. A model-free check runs one to ten steps.

Once you have permission and the authorized image is installed locally, run the checks below. The runner matches the local image against the digest shown by `control plan --brief`, uses a loopback port and never downloads an image.

```bash
python -I scripts/plasma_bench.py control check --task T1 --steps 3 --output-dir artifacts/checks/t1
python -I scripts/plasma_bench.py control check --task T2 --strategy A2 --profile half --steps 5 --output-dir artifacts/checks/t2
python -I scripts/plasma_bench.py control check --task T3 --shot 21747_lin --strategy A3 --steps 5 --output-dir artifacts/checks/t3
python -I scripts/plasma_bench.py control check --task T4 --strategy A2 --profile zero --steps 6 --output-dir artifacts/checks/t4
python -I scripts/plasma_bench.py control report artifacts/checks --brief
```

Expect four verified checks and zero episodes included in the study means. The check command sends zero volts, records a synthetic flag and never starts a language model. Use new output directories for subsequent runs.

## 3. Install a client

You only need the client you intend to run. Both require Linux namespace support. A client preflight initializes its sandbox without sending a model request. Run on a dedicated evaluation host, with unrelated credentials and project files outside client installation directories.

### Codex CLI

Use Node.js and npm. This release was tested with Node.js 24. A local prefix keeps the pinned version separate from other installations.

```bash
npm install --prefix "$PWD/.clients/codex" --no-save --ignore-scripts @openai/codex@0.177.3
export PATH="$PWD/.clients/codex/node_modules/.bin:$PATH"
codex --version
python -I scripts/plasma_bench.py control doctor --client codex-cli
```

Before a real run, use `codex login` with an account authorized for the requested model and effort. The adapter starts one ephemeral `codex exec` process per episode. The tool sandbox can read the assigned client, write to its exchange directory and use the required system programs. It has no tool network access. The launcher disables web search, apps, hooks, plugins, memories and multi-agent tools. The evaluator records command classifications and hashes.

### DeepSeek Harness

Install the Linux `bubblewrap` package using your distribution's package manager. Verify that `bwrap` is on PATH and that unprivileged user namespaces work. The sandbox runs `/usr/bin/python3`, so install the SDK for that interpreter into a dedicated directory. Keep this directory free of credentials.

```bash
bwrap --version
export FUABENCH_DSH_DIR="$PWD/.clients/deepseek"
mkdir -p "$FUABENCH_DSH_DIR"
/usr/bin/python3 -m pip install --target "$FUABENCH_DSH_DIR" -r requirements-deepseek.txt
python -I scripts/plasma_bench.py control doctor --client deepseek-harness
```

The adapter uses the official SDK and matching runtime binary with profile `sdk-minimal`. Its requested model is `deepseek-flash`. The original service target was `DeepSeek-V4.1-Flash-1214`. Verify your endpoint's alias mapping independently. The relay expects an HTTPS Messages API root ending in `/v1`, Bearer authentication, `POST /messages`, streaming events, enabled thinking and the requested effort. It passes a 393,216-token output ceiling, sets a 1,000,000-token default context window and accepts no retry after truncation. The service must support these settings.

Before a real run, set these variables in the evaluator shell using Bash. Use the API root supplied by your provider. Enter the key at the hidden prompt.

```bash
read -r -p 'Messages API root ending in /v1 > ' DEEPSEEK_BASE_URL
read -r -s -p 'DeepSeek API key > ' DEEPSEEK_API_KEY
printf '\n'
export DEEPSEEK_BASE_URL DEEPSEEK_API_KEY
```

The runtime runs in a private network namespace. A host relay adds credentials and forwards only the allowed Messages fields. It buffers each streamed result until the tool call is complete. It discards truncated tool commands and records the cutoff. Only the evaluator has the real upstream key.

## 4. Run an episode or a study

First preview a single published condition. Single cases default to `seed01`. The `plan` and `study` commands include all seed sets unless you specify `--seed-set`.

```bash
python -I scripts/plasma_bench.py control run --client codex-cli --effort ultra --task T3 --shot 21747_lin --strategy A1 --seed-set seed01
```

The next commands start real clients and **can incur charges**. A short run checks account and service compatibility. Omit `--steps` for the full horizon.

```bash
python -I scripts/plasma_bench.py control run --client codex-cli --effort ultra --task T3 --shot 21747_lin --strategy A1 --seed-set seed01 --steps 3 --execute --output-dir artifacts/codex-smoke
python -I scripts/plasma_bench.py control run --client deepseek-harness --effort high --task T4 --shot 21311_150 --strategy A2 --seed-set seed01 --execute --output-dir artifacts/deepseek-t4
```

Use `study` with the same filters as `plan` for a registered subset. The explicit episode cap must cover the whole selection. The following pair previews and then runs the two shots in one condition.

```bash
python -I scripts/plasma_bench.py control plan --client codex-cli --task T2 --effort max --strategy A3 --seed-set seed03 --brief
python -I scripts/plasma_bench.py control study --client codex-cli --task T2 --effort max --strategy A3 --seed-set seed03 --max-episodes 2 --execute --output-dir artifacts/codex-pair
```

### Run only the 24 added Codex CLI episodes

The public plan adds high-noise A1 episodes for `seed01` at all three Codex reasoning efforts. Each effort covers four tasks with two shots each. If you already ran the earlier plan, use these filters to select just the 24 additional episodes. The first command previews the selection. The second starts billable runs in a new directory. Keep these results separate from earlier runs and record the revision used for each.

```bash
python -I scripts/plasma_bench.py control plan --client codex-cli --strategy A1 --profile high --seed-set seed01 --brief
python -I scripts/plasma_bench.py control study --client codex-cli --strategy A1 --profile high --seed-set seed01 --max-episodes 24 --execute --output-dir artifacts/codex-a1-high-seed01
```

### Run the full study

Prepare both clients and review the preview before starting the full study. It already includes the 24 episodes above. The 576 episodes allow up to 139,536 control decisions. A client can use multiple provider calls for a single decision.

```bash
python -I scripts/plasma_bench.py control plan --brief
python -I scripts/plasma_bench.py control study --execute --max-episodes 576 --output-dir artifacts/control-study
python -I scripts/plasma_bench.py control report artifacts/control-study --brief
```

The default per-decision deadline is 3,600 seconds. A transport or simulator failure stops the series. Preserve the failed directory and investigate before creating a new run. The controller never retries an uncertain action. The `run` command can also exercise a supported combination outside the published roster. The plan marks it with `registered=false` and the report keeps it separate.

## 5. Interpret observations and actions

The model receives the [opening assignment](../src/plasma_harness/prompts.py) and [observation instructions](../src/plasma_bench/prompts.py). Every episode has a fresh conversation and workspace. The assigned `control.py` accepts only `observe` and `submit`. The revision changes after each accepted decision. Observing does not advance time. A stale revision cannot consume another step. The action contains exactly one key, `volts_V`, with a rectangular array of finite numeric absolute voltages. The evaluator rejects extra keys, booleans and out-of-range requests.

| Strategy | Matrix | Application | Maximum decisions on T1–T3 / T4 |
| --- | --- | --- | ---: |
| A1 | 1 × 7 | One step per decision | 400 / 350 |
| A2 | 4 × 7 | Four successive rows, 1 ms each | 100 / 88 |
| A3 | 1 × 7 | Hold the row for 4 ms | 100 / 88 |

There is no feedback inside an action block. A partial final block still requires the full matrix. The evaluator stops at the planned horizon. Read `channels`, `low` and `high` from the current observation. The last column has different request bounds across the two pipelines.

| Tasks | Channel order | Inclusive lower bounds (V) | Inclusive upper bounds (V) |
| --- | --- | --- | --- |
| T1–T3 | CS, PS1-2, PS3-4, PS5-6, PS7-8, PS9-10, VS | −1499, −230, −172, −172, −348, −348, −270 | 100, 230, 172, 172, 348, 348, 270 |
| T4 | CS, PF1-2, PF3-4, PF5-6, PF7-8, PF9-10, VS | −1500, −231, −173, −173, −348, −348, −80 | 500, 231, 173, 173, 348, 348, 80 |

**T1–T3** expose up to 16 measured frames, including the current one, ordered oldest first. Ip and coil currents use A. The VS supply has an 80 V physical full scale. The evaluator applies paired-coil expansion, slew limits and calibration. **T4** exposes 11 history rows and 10 future references, with Ip in kA. Missing history starts with repeated reset measurements and zero requests. CS and PF supply delays range from 2 to 5 ms, and VS delays range from 0 to 1 ms.

| Profile | Gaussian standard deviation multiplier | Measurement delay |
| --- | ---: | ---: |
| `high` | 1 | 6 ms |
| `half` | 0.5 | 3 ms |
| `zero` | 0 | 0 ms |

The high profile adds standard deviations of 6,000 A to Ip, 0.01 m to Rmin, 0.03 m to Rmax, 0.03 to elongation and 0.0001 Wb/rad to both `x_fx` and FB for T1–T3. For T4 the four standard deviations are 10 kA, 0.01 m, 0.01 m and 0.03. The zero profile retains supply dynamics. These history lengths describe one public observation. Each client also manages its own conversational context.

## 6. Score and verify

Tracking fraction is the number of post-action frames satisfying every target divided by the planned step count. The evaluator uses undelayed simulation truth. The reset frame can reveal a current violation but earns no tracking time. Unobserved steps after termination earn no credit. Tolerances include their boundaries.

| Task | Targets and tolerances |
| --- | --- |
| T1 | R = 0.840 ± 0.010 m, Z = −0.015 ± 0.005 m for 23372 or −0.005 ± 0.005 m for 21747_lin, Ip = 400,000 ± 15,000 A |
| T2 | Ip = 400,000 ± 15,000 A, Rmin = 0.29 ± 0.02 m, Rmax = 1.29 ± 0.03 m, elongation = 1.8 ± 0.08 |
| T3 | Ip = 400,000 ± 15,000 A, Rmin = 0.29738 ± 0.02 m, Rmax = 1.25455 ± 0.03 m and all four X-points below |
| T4 | Errors up to 5 kA, 0.002 m, 0.004 m and 0.02 for Ip, Rmin, Rmax and elongation against [the interpolated references](../src/plasma_bench/ramp/plan.py) |

T1 uses the average of `lcfs_r[2]` and `lcfs_r[6]` for R. The [fixed-target scorer](../src/plasma_bench/hfm/tasks.py) checks all 12 coil currents. The limits are 30 kA on CS, 12 kA on each PF coil and 4 kA on VS. A full successful run also needs at least 300 in-band steps for T1 or T2, or 151 for T3, with no failure or current violation.

| T3 observation order | R (m) | Z (m) |
| --- | ---: | ---: |
| Upper secondary | 0.70368 | 1.30934 |
| Upper primary | 0.62747 | 1.01523 |
| Lower primary | 0.62392 | −1.01825 |
| Lower secondary | 0.70334 | −1.30857 |

All four points must be valid. For each upper/lower pair, compute the RMS of its two Euclidean position errors and the RMS of its two `x_fx - FB` values. The primary and secondary position limits are 0.03 m and 0.05 m respectively. Both flux limits are 0.0002 Wb/rad.

T4 begins at 150 ms and ends at 500 ms. The [ramp scorer](../src/plasma_bench/ramp/scoring.py) reports ramp, transition and flat-top fractions over step end times 151–300, 301–320 and 321–500 ms. Its continuous reward weights geometry at 60%, current tracking at 20% and elongation at 20%, with an additional coil cost. A physical failure earns −5 on the terminal step. Coil limits are 45 kA for CS, 14 kA per PF coil and 4 kA for VS. T4 has no binary pass threshold.

Use `control report` to recompute scores, verify block application and compare saved prompt and event hashes. The output groups full registered episodes by task, client, model, effort, strategy and profile. It includes physical failures, invalid replies and confirmed output cutoffs with the planned denominator. Keep short checks, custom combinations and infrastructure failures separate. Report the observed episode count and reasons for any missing sessions. Treat each episode as a unit of analysis, since adjacent milliseconds share the same trajectory.
