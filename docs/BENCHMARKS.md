# ToolCase benchmarks

Reproducible benchmark for the token-efficiency claim and local execution time.
Everything is measured on a fixed fixture; nothing is estimated from vendor
claims.

```bash
python benchmarks/run_benchmark.py --runs 3
python benchmarks/run_benchmark.py --runs 3 --json --output benchmarks/results-5.6.0.json
```

## Method

- **Fixture**: 12 small source files (`benchmarks/run_benchmark.py`,
  `FIXTURE_FILES`) totalling 2,238 input tokens with the default estimator
  (`estimate:chars/4`, because the optional `tiktoken` extra was not installed
  in the benchmark environment). It contains intentional TODOs, complexity,
  a demo eval call, demo credential strings and clean filler files.
- **Baseline tokens**: concatenation of every fixture source file, i.e. what an
  agent would load if it read the whole fixture to find the same issues.
- **Tool tokens**: size of one compact `toolcase.result/v1` envelope printed by
  `improve.py --json` with default `--max-items 20` and `--max-chars 6000`.
- **Time**: wall-clock local subprocess time of the ToolCase CLI, median of 3
  runs per scenario. Fixture read time is reported separately.
- **Scenarios**: `security_scan`, `todo_tracker`, `complexity`, `core_scan`.
- **Not measured**: LLM inference latency, provider pricing/API cost, and answer
  quality. Fewer input tokens means less context to process, not a guaranteed
  wall-clock speedup of a particular model.

## Recorded result (5.6.0, 2026-12-19)

Environment: Python 3.14.3, `Windows-11-10.0.26300-SP0`; JSON in
`benchmarks/results-5.6.0.json`.

| Scenario | Median local time | Tool tokens | Baseline tokens | Token reduction | Findings | Status |
|----------|------------------:|------------:|----------------:|----------------:|---------:|--------|
| `security_scan` | 364.0 ms | 295 | 2,238 | 86.8% | 3 | findings |
| `todo_tracker` | 359.2 ms | 726 | 2,238 | 67.6% | 9 | findings |
| `complexity` | 370.1 ms | 1,265 | 2,238 | 43.5% | 0 | ok |
| `core_scan` | 1,468.1 ms | 1,479 | 2,238 | 33.9% | 18 | findings |
| **Total (4 tasks)** | **2,561.4 ms** | **3,765** | **8,952** | **57.9%** | | |

Baseline fixture read time (Python `Path.read_text` of all 12 files): 8.91 ms.
`core_scan` aggregates ten tools into one envelope and is the slowest scenario;
it still fits the 6,000-character budget (`truncated: false`).

## Limits of this benchmark

- The fixture is small (2,238 tokens per task) and intentionally seeded with
  findings. On a larger real repository both baseline and tool output grow;
  `--max-chars` bounds the tool output while the baseline grows linearly.
- The token count is a character-based estimate when `tiktoken` is not
  installed. Install `toolcase[tokens]` to reproduce with `cl100k_base`; the
  reported `token_method` in the JSON says which method was used.
- Only local tool time is measured. AI reading/reasoning time is not measured
  and is not claimed as a speedup.
- Results are machine- and fixture-dependent; do not present them as a general
  guarantee. Re-run the command above to compare on another machine.
