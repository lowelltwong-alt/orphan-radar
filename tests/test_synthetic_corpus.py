import pytest

from orphan_radar.core.settings import RadarSettings
from orphan_radar.eval.link_reconstruction import make_eval_summary
from orphan_radar.eval.synthetic_corpus import SyntheticCorpusSpec, write_synthetic_corpus
from orphan_radar.graph.build_graph import build_link_graph
from orphan_radar.ingest.loader import load_notes

SMALL = SyntheticCorpusSpec(topics=4, groups_per_topic=3, notes_per_group=6)


def test_corpus_is_deterministic(tmp_path):
    write_synthetic_corpus(tmp_path / 'a', SMALL)
    write_synthetic_corpus(tmp_path / 'b', SMALL)
    first = {p.name: p.read_text(encoding='utf-8') for p in (tmp_path / 'a').iterdir()}
    second = {p.name: p.read_text(encoding='utf-8') for p in (tmp_path / 'b').iterdir()}
    assert first == second
    assert len(first) == 4 * 3 * 6


def test_most_links_stay_inside_the_planted_group(tmp_path):
    group_of = write_synthetic_corpus(tmp_path, SMALL)
    notes, _ = load_notes(tmp_path, RadarSettings())
    by_id = {note.note_id: note.title for note in notes}
    graph = build_link_graph(list(notes))
    inside = total = 0
    for source, target in graph.edges():
        total += 1
        inside += group_of[by_id[source]] == group_of[by_id[target]]
    assert total == len(notes) * SMALL.links_per_note
    assert inside / total > 0.75


def test_ranker_beats_chance_on_planted_structure(tmp_path):
    write_synthetic_corpus(tmp_path, SMALL)
    settings = RadarSettings()
    notes, _ = load_notes(tmp_path, settings)
    chance = 5 / (len(notes) - 1)
    runs = [make_eval_summary(notes, settings, holdout_ratio=0.10, seed=s) for s in range(3)]
    mean_recall = sum(r.recall_at_5 for r in runs) / len(runs)
    assert all(r.scored_edges > 0 for r in runs)
    assert mean_recall > 3 * chance


def test_invalid_specs_are_rejected():
    with pytest.raises(ValueError):
        SyntheticCorpusSpec(topics=1)
    with pytest.raises(ValueError):
        SyntheticCorpusSpec(group_word_share=0.7, topic_word_share=0.5)
    with pytest.raises(ValueError):
        SyntheticCorpusSpec(outside_group_link_rate=1.5)
