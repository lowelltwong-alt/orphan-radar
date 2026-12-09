"""Deterministic synthetic note corpus with planted topic structure.

The bundled demo vault has 8 notes and 7 links, which is too few to measure
anything. This module writes a larger vault whose structure is known in
advance, so link reconstruction can be measured without private notes.

The structure has two levels. Each note belongs to a small group, and each
group belongs to a topic. A note's body mixes words from its group's
vocabulary, its topic's vocabulary and a vocabulary shared by every note, and
it links mostly to notes in its own group. ``group_word_share`` and
``topic_word_share`` control how much lexical signal there is: near 0 the
text carries no information about where a note belongs.

Two levels matter for measurement. With topics alone, every note on a topic
is an equally good link target, so even a perfect ranker could only guess
among them and recall@5 would be capped near 5 / (notes per topic).

Limits, stated once here so nobody reads the results as more than they are:
the vocabulary is made of invented words, so there are no synonyms, no
morphology and no polysemy. A link is plausible in this corpus exactly when
two notes share a group. Real vaults are messier than that.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path

_CONSONANTS = 'bdfgklmnprstvz'
_VOWELS = 'aeiou'


@dataclass(frozen=True)
class SyntheticCorpusSpec:
    topics: int = 9
    groups_per_topic: int = 5
    notes_per_group: int = 8
    words_per_note: int = 60
    group_vocabulary: int = 15
    topic_vocabulary: int = 40
    shared_vocabulary: int = 300
    group_word_share: float = 0.15
    topic_word_share: float = 0.20
    links_per_note: int = 3
    outside_group_link_rate: float = 0.15
    tag_rate: float = 0.5
    seed: int = 7

    def __post_init__(self) -> None:
        if self.topics < 2 or self.groups_per_topic < 1 or self.notes_per_group < 2:
            raise ValueError('need at least 2 topics, 1 group per topic and 2 notes per group')
        if self.group_word_share < 0 or self.topic_word_share < 0:
            raise ValueError('word shares must not be negative')
        if self.group_word_share + self.topic_word_share > 1.0:
            raise ValueError('group_word_share + topic_word_share must not exceed 1')
        if not 0.0 <= self.outside_group_link_rate <= 1.0:
            raise ValueError('outside_group_link_rate must be within [0, 1]')
        if not 0.0 <= self.tag_rate <= 1.0:
            raise ValueError('tag_rate must be within [0, 1]')
        if self.links_per_note < 1:
            raise ValueError('links_per_note must be at least 1')


def _invented_words(rng: random.Random, count: int, taken: set[str]) -> list[str]:
    words: list[str] = []
    while len(words) < count:
        syllables = rng.randint(2, 3)
        word = ''.join(rng.choice(_CONSONANTS) + rng.choice(_VOWELS) for _ in range(syllables))
        if word not in taken:
            taken.add(word)
            words.append(word)
    return words


def write_synthetic_corpus(out_dir: Path, spec: SyntheticCorpusSpec | None = None) -> dict[str, int]:
    """Write the corpus as Markdown files. Returns a map of note title to group index."""
    spec = spec or SyntheticCorpusSpec()
    rng = random.Random(spec.seed)
    taken: set[str] = set()
    shared = _invented_words(rng, spec.shared_vocabulary, taken)
    topic_words = [_invented_words(rng, spec.topic_vocabulary, taken) for _ in range(spec.topics)]
    group_count = spec.topics * spec.groups_per_topic
    group_words = [_invented_words(rng, spec.group_vocabulary, taken) for _ in range(group_count)]

    # Titles are opaque ids on purpose: a title that named its group would let
    # title similarity recover every link without reading the body.
    titles: list[list[str]] = [
        [f'Note {group:03d}-{index:02d}' for index in range(spec.notes_per_group)]
        for group in range(group_count)
    ]
    everything = [title for group in titles for title in group]
    group_of = {title: group for group, members in enumerate(titles) for title in members}

    out_dir.mkdir(parents=True, exist_ok=True)
    for group, members in enumerate(titles):
        topic = group // spec.groups_per_topic
        for title in members:
            words: list[str] = []
            for _ in range(spec.words_per_note):
                draw = rng.random()
                if draw < spec.group_word_share:
                    words.append(rng.choice(group_words[group]))
                elif draw < spec.group_word_share + spec.topic_word_share:
                    words.append(rng.choice(topic_words[topic]))
                else:
                    words.append(rng.choice(shared))

            targets: list[str] = []
            while len(targets) < min(spec.links_per_note, spec.notes_per_group - 1):
                outside = rng.random() < spec.outside_group_link_rate
                pick = rng.choice(everything if outside else members)
                if pick != title and pick not in targets:
                    targets.append(pick)

            lines: list[str] = []
            if rng.random() < spec.tag_rate:
                lines += ['---', f'tags: [topic{topic:02d}]', '---']
            lines += [f'# {title}', '', ' '.join(words), '']
            lines.append('Related: ' + ' '.join(f'[[{target}]]' for target in targets))
            (out_dir / f'{title}.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return group_of
