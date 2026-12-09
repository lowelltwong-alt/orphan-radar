# Orphan Radar

[![CI](https://github.com/lowelltwong-alt/orphan-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/lowelltwong-alt/orphan-radar/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)

Orphan Radar is a **local-first knowledge-graph maintenance engine**.

It scans a folder of Markdown/text notes, detects hard and weak orphan notes, assigns them to likely graph communities, ranks candidate target notes, detects bridge candidates, and writes a human-reviewable report.

It does **not** send note content to external services. It does **not** call LLMs. Scanning does **not** mutate source files; links are written only by the separate, opt-in `apply` step after a person accepts them. The current implementation is classical: NetworkX graph structure plus scikit-learn TF-IDF.

## Core loop

1. Scan notes.
2. Build a local graph from existing links.
3. Build a TF-IDF similarity layer.
4. Detect hard and weak orphan notes.
5. Route each orphan to likely communities.
6. Rank specific candidate targets inside those communities.
7. Penalize generic hubs without punishing specific authority nodes.
8. Detect bridge candidates between weakly connected communities.
9. Generate evidence packets and a review report.
10. Verify source files were not modified.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
orphan-radar scan --src ./examples/demo_notes --out ./radar_output
```

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
orphan-radar scan --src .\examples\demo_notes --out .\radar_output
```

## CLI

```bash
orphan-radar scan --src ./examples/demo_notes --out ./radar_output
orphan-radar status --src ./examples/demo_notes
orphan-radar eval --src ./examples/demo_notes --out ./radar_eval
orphan-radar eval --src ./examples/demo_notes --out ./radar_eval --calibrate --trials 40
orphan-radar lineage
```

### Accept and apply

`scan` writes `review_report.md` with a checkbox per suggestion. Tick
`[x] Accept` on the ones worth keeping, then:

```bash
orphan-radar apply --src ./notes --report ./radar_output/review_report.md          # show the plan
orphan-radar apply --src ./notes --report ./radar_output/review_report.md --write  # write it
```

`apply` is the only command that changes a note, and only with `--write`. It
appends each accepted link as a bullet under a `## Related` heading at the end
of the source note. It never edits or removes an existing line, skips links
that already exist, and is safe to run twice.

`eval` runs a label-free **link-reconstruction proxy**: it hides a fraction of the
existing resolved links (`--holdout`, default 10%), strips the hidden link markup,
re-runs the real ranker, and reports `recall@1/3/5` and mean reciprocal rank for how
often the held-out target is recovered. `--calibrate` does a random search over the
linear scoring weights, maximising proxy `recall@5`, and reports baseline-vs-best so a
human decides whether to adopt the tuned vector. No labelled data required.

## Outputs

A scan writes:

```text
radar_output/
  graph.json
  communities.json
  orphan_notes.jsonl
  candidate_edges.jsonl
  bridge_candidates.jsonl
  evidence_packets.jsonl
  review_report.md
  run_summary.json
```

## Current limits

- Supports `.md` and `.txt` files.
- Uses local TF-IDF, not semantic embeddings.
- Never applies a link on its own. A person ticks Accept, then runs `apply --write`.
- `scan`, `status` and `eval` do not mutate source notes.
- Quantum algorithms are not implemented. See `docs/QUANTUM_ROADMAP.md` for a sober future-research framing.

## Lineage note

Orphan Radar is a small practical descendant of three ideas: PageRank-style graph authority, Shannon-style uncertainty reduction, and human-reviewed knowledge curation. Hubs can route attention, but specific evidence-backed links reduce uncertainty. See `docs/LINEAGE.md`.
