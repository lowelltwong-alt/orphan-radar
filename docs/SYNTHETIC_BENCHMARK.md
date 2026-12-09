# Synthetic benchmark

Status: evidence note. A measurement on a generated corpus with known
structure. It is not a result on a real vault.

## Why this exists

The demo vault has 8 notes and 7 links. One hidden link is the whole test set,
so every earlier number in this repository is a single draw. This benchmark
gives the ranker 360 notes and 108 hidden links per run, with the right answer
known in advance.

## The corpus

`orphan_radar.eval.synthetic_corpus` writes a deterministic vault:

- 9 topics, 5 groups per topic, 8 notes per group (360 notes).
- Each note body is 60 invented words: 15% from its group's vocabulary, 20% from
  its topic's vocabulary, 65% shared noise.
- Each note links to 3 others. 85% of those picks come from its own group, the
  rest from anywhere in the vault.
- Half the notes carry a topic tag. Titles are opaque ids, so a title never
  gives the answer away.

## Method

Hide 10% of links (108 of 1,080), strip their markup, rebuild the graph, and
ask the ranker for candidates for each source note. Record where the hidden
target lands. Repeat for 5 holdout seeds and report the mean and the standard
deviation across seeds.

```bash
python scripts/benchmark_synthetic.py --seeds 5 --json benchmark.json
```

This takes about three minutes on one core.

## Results

Chance is 5 / 359 = 0.014 for recall@5.

| Configuration | recall@1 | recall@3 | recall@5 | MRR |
|---|---|---|---|---|
| default weights | 0.100 ± 0.018 | 0.315 ± 0.029 | 0.519 ± 0.047 | 0.282 ± 0.017 |
| information gain off | 0.100 ± 0.018 | 0.317 ± 0.032 | 0.519 ± 0.047 | 0.282 ± 0.017 |
| text signals only | 0.085 ± 0.018 | 0.309 ± 0.052 | 0.543 ± 0.042 | 0.273 ± 0.019 |
| structure signals only | 0.039 ± 0.028 | 0.106 ± 0.023 | 0.170 ± 0.030 | 0.140 ± 0.025 |

"Text signals" are title, content and tag similarity. "Structure signals" are
every other weight: folder proximity, local authority, specificity, route
coherence, information gain and the hub penalty.

## What this shows

1. **The ranker works on planted structure.** The hidden target is in the top 5
   about half the time, roughly 37 times the chance rate.
2. **The information-gain feature is still inert.** Turning it off changes
   recall@5 by nothing and recall@3 by less than a tenth of the seed-to-seed
   spread. This agrees with the 8-note study in
   `INFORMATION_GAIN_SENSITIVITY.md`, now on 540 hidden links across seeds
   instead of 7.
3. **The structure weights do not add measurable recall here.** Text signals
   alone score 0.543 against 0.519 for the full default vector. The difference
   is inside one standard deviation, so the honest reading is "no detectable
   effect", not "text only is better".
4. **Structure alone still carries signal**: 0.170 is about 12 times chance.
5. **Top-1 is weak.** recall@1 is 0.10. Each group has several equally valid
   targets, so some of this is the corpus and not the ranker, but the tool should
   be presented as a shortlist generator and not as a single-answer recommender.

## What this does not show

- Nothing about real notes. Invented words have no synonyms and no shared
  stems, which flatters TF-IDF. Two notes about the same idea in different
  words would not match here or anywhere else in the current pipeline.
- Nothing about orphan handling specifically. Hidden links come from connected
  notes. A true orphan has no remaining links to route by, which makes the text
  signals matter more than this table suggests.
- Nothing about calibration. Weights were not tuned on this corpus.
- Folder proximity cannot contribute: the corpus is a single flat folder.

## Open decisions this raises

- Remove the information-gain feature, or keep it only as a reported metric.
  `ROADMAP.md` already says to consider removal if it stays inert.
- Re-run on a real vault of a few hundred notes before changing any default.
