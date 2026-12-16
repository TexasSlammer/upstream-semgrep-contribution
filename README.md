# Semgrep · Closing a PyYAML rule coverage gap

[Upstream issue #4135](https://github.com/semgrep/semgrep-rules/issues/4135) · [Rule change](rule/avoid-pyyaml-load.yaml) · [Regression suite](rule/avoid-pyyaml-load.py) · [CI](.github/workflows/ci.yml)

I found false negatives in Semgrep’s `avoid-pyyaml-load` rule for unsafe deserialization ([CWE-502](https://cwe.mitre.org/data/definitions/502.html)). The original rule missed positional loader arguments and some imported names. I extended the patterns and added controls for safe loaders and local names that shadow imports.

This repository contains the proposed fix. I reported it upstream in [semgrep/semgrep-rules#4135](https://github.com/semgrep/semgrep-rules/issues/4135). The results below compare the local patch with a pinned upstream revision.

## Evidence

| Question | Result | Evidence |
|---|---|---|
| Did coverage improve? | **7 → 17 probe matches**, 10 gained and 0 lost | [File and line comparison](reproduction/evidence-probe-corpus.txt) |
| Does the suite catch the original defect? | The original rule missed 8 expected findings. The patch passes the extended suite with 8 new positive and 6 new negative cases. | [Test differential](reproduction/test-suite-differential.txt) |
| Did the patch add noise? | **0 new false positives across 3,578 Python files** in six pinned projects. All three existing findings were retained. | [Archived three-way comparison](measurement/fp-scan-results.txt) |
| What did the extra coverage cost? | The recorded standalone scan of 3,121 files took 6.8 s before and 14.3 s after. | [Variant timings and protocol](measurement/benchmark-variants.txt) |

The six-project result describes the archived November 6, 2026 run. The original capture counted 3,577 files. The final comparison included one additional generated template and checked target counts. No new findings appeared in that sample. The result does not estimate accuracy on other codebases.

## Reproduce the fixture comparison

From the repository root in a clean Python 3.12 environment, run

```sh
python -m pip install semgrep==1.183.0
python verify.py
```

[The verifier](verify.py) checks the extended test suite, downloads the [pinned upstream rule](https://github.com/semgrep/semgrep-rules/blob/16b9e6d45f10649f6a531ec4838ed9924372c3bc/python/lang/security/deserialization/avoid-pyyaml-load.yaml), verifies its SHA-256 digest and compares exact finding locations on the same ten fixture files. Pass `--baseline path/to/rule.yaml` to use a local copy. Semgrep parses the fixtures as source text. Do not execute them.

CI also checks the arithmetic in the archived six-project table. It does not rescan those repositories or benchmark runtime. The [case study](CASE-STUDY.md) describes the design, [guard tests](reproduction/guard-battery.txt) and [alternative patterns](rule/variants/README.md). The [walkthrough](WALKTHROUGH.md) records the original development process and AI assistance.
