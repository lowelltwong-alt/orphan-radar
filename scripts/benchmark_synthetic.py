"""Link-reconstruction benchmark on the planted synthetic corpus.

Writes the corpus from ``orphan_radar.eval.synthetic_corpus``, hides a share of
its links, and measures how often the ranker puts the hidden target in the top
k. Runs several holdout seeds and reports the mean and the spread, because one
seed is one draw.

Configurations compared:

- ``default``           the shipped weights
- ``information_gain_off``  the shipped weights with the entropy feature inert
- ``text_only``         title, content and tag similarity only
- ``structure_only``    every weight except title, content and tag similarity

Usage:
    python scripts/benchmark_synthetic.py
    python scripts/benchmark_synthetic.py --seeds 5 --json benchmark.json
"""

from __future__ import annotations

import argparse
import json
import statistics
import tempfile
from dataclasses import asdict, replace
from pathlib import Path

from orphan_radar.core.settings import RadarSettings
from orphan_radar.eval.link_reconstruction import WEIGHT_FIELDS, make_eval_summary
from orphan_radar.eval.synthetic_corpus import SyntheticCorpusSpec, write_synthetic_corpus
from orphan_radar.ingest.loader import load_notes

TEXT_FIELDS = ('title_similarity', 'content_similarity', 'tag_similarity')
METRICS = ('recall_at_1', 'recall_at_3', 'recall_at_5', 'mean_reciprocal_rank')


def configurations(base: RadarSettings) -> dict[str, RadarSettings]:
    text_only = {name: 0.0 for name in WEIGHT_FIELDS if name not in TEXT_FIELDS}
    structure_only = {name: 0.0 for name in TEXT_FIELDS}
    return {
        'default': base,
        'information_gain_off': replace(base, information_gain=0.0, information_gain_boost=0.0),
        'text_only': replace(base, information_gain_boost=0.0, **text_only),
        'structure_only': replace(base, **structure_only),
    }


def run(spec: SyntheticCorpusSpec, seeds: int, holdout: float) -> dict:
    base = RadarSettings()
    with tempfile.TemporaryDirectory() as tmp:
        write_synthetic_corpus(Path(tmp), spec)
        notes, _ = load_notes(Path(tmp), base)

    report: dict = {
        'corpus': asdict(spec),
        'notes': len(notes),
        'holdout': holdout,
        'seeds': seeds,
        # A ranker that orders the other notes at random puts the target in the
        # top k with probability k / (notes - 1).
        'random_baseline_recall_at_5': round(5 / (len(notes) - 1), 4),
        'results': {},
    }
    for name, settings in configurations(base).items():
        runs = [make_eval_summary(notes, settings, holdout_ratio=holdout, seed=s) for s in range(seeds)]
        report['hidden_edges_per_seed'] = runs[0].hidden_edges
        report['results'][name] = {
            metric: {
                'mean': round(statistics.fmean(getattr(r, metric) for r in runs), 4),
                'stdev': round(statistics.stdev(getattr(r, metric) for r in runs), 4) if seeds > 1 else 0.0,
            }
            for metric in METRICS
        }
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--seeds', type=int, default=5, help='Number of holdout seeds.')
    parser.add_argument('--holdout', type=float, default=0.10, help='Share of links to hide.')
    parser.add_argument('--json', type=Path, default=None, help='Also write the report here.')
    args = parser.parse_args()

    report = run(SyntheticCorpusSpec(), seeds=args.seeds, holdout=args.holdout)
    text = json.dumps(report, indent=2)
    if args.json:
        args.json.write_text(text + '\n', encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
