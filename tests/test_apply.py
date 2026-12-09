from pathlib import Path

from orphan_radar.core.pipeline import run_scan
from orphan_radar.core.settings import RadarSettings
from orphan_radar.ingest.loader import load_notes
from orphan_radar.review.apply import append_links, apply_plan, parse_accepted, plan_links

REPORT = """# Orphan Radar Review

## Track 1 — Cleanup Queue: Hard Orphans

### 1. **Loose Note** → **Hub Note**

- Priority score: `0.300`
- Review:
  - [x] Accept
  - [ ] Reject

Suggested link: `[[Hub Note]]`

### 2. **Loose Note** → **Other Note**

- Review:
  - [ ] Accept
  - [x] Reject

### 3. **Linked Note** → **Hub Note**

- Review:
  - [X] Accept

---

## Track 3 — Bridge Candidates

### 1. **Loose Note**

- Review:
  - [x] Accept
"""


def _vault(tmp_path: Path) -> Path:
    src = tmp_path / 'vault'
    src.mkdir()
    (src / 'Loose Note.md').write_text('# Loose Note\n\nSome text.\n', encoding='utf-8')
    (src / 'Hub Note.md').write_text('# Hub Note\n\nCentral.\n', encoding='utf-8')
    (src / 'Other Note.md').write_text('# Other Note\n\nElsewhere.\n', encoding='utf-8')
    (src / 'Linked Note.md').write_text('# Linked Note\n\nSee [[Hub Note]].\n', encoding='utf-8')
    return src


def test_only_ticked_items_with_a_target_are_accepted():
    assert parse_accepted(REPORT) == [('Loose Note', 'Hub Note'), ('Linked Note', 'Hub Note')]


def test_unticked_report_accepts_nothing():
    assert parse_accepted(REPORT.replace('[x]', '[ ]').replace('[X]', '[ ]')) == []


def test_plan_skips_links_that_already_exist_and_unknown_notes(tmp_path):
    src = _vault(tmp_path)
    accepted = parse_accepted(REPORT) + [('Loose Note', 'Missing'), ('Nobody', 'Hub Note')]
    statuses = [item.status for item in plan_links(src, accepted)]
    assert statuses == ['add', 'already_linked', 'target_not_found', 'source_not_found']


def test_dry_run_changes_nothing_and_write_only_appends(tmp_path):
    src = _vault(tmp_path)
    before = {p.name: p.read_text(encoding='utf-8') for p in src.iterdir()}
    planned = plan_links(src, parse_accepted(REPORT))
    assert {p.name: p.read_text(encoding='utf-8') for p in src.iterdir()} == before

    changed = apply_plan(planned)
    assert [p.name for p in changed] == ['Loose Note.md']
    after = (src / 'Loose Note.md').read_text(encoding='utf-8')
    assert after.startswith(before['Loose Note.md'].rstrip('\n'))
    assert after.endswith('## Related\n\n- [[Hub Note]]\n')
    for name in ('Hub Note.md', 'Other Note.md', 'Linked Note.md'):
        assert (src / name).read_text(encoding='utf-8') == before[name]


def test_applying_twice_adds_the_link_once(tmp_path):
    src = _vault(tmp_path)
    apply_plan(plan_links(src, parse_accepted(REPORT)))
    once = (src / 'Loose Note.md').read_text(encoding='utf-8')
    assert apply_plan(plan_links(src, parse_accepted(REPORT))) == []
    assert (src / 'Loose Note.md').read_text(encoding='utf-8') == once


def test_append_reuses_a_trailing_related_section_only():
    trailing = append_links('# A\n\nBody.\n\n## Related\n\n- [[X]]\n', ['[[Y]]'])
    assert trailing == '# A\n\nBody.\n\n## Related\n\n- [[X]]\n- [[Y]]\n'
    middle = append_links('# A\n\n## Related\n\n- [[X]]\n\n## Notes\n\nMore.\n', ['[[Y]]'])
    assert middle.endswith('## Notes\n\nMore.\n\n## Related\n\n- [[Y]]\n')
    assert append_links('# A\r\n\r\nBody.\r\n', ['[[Y]]']) == '# A\r\n\r\nBody.\r\n\r\n## Related\r\n\r\n- [[Y]]\r\n'


def test_link_uses_the_file_name_when_it_differs_from_the_title(tmp_path):
    src = _vault(tmp_path)
    (src / 'hub-2.md').write_text('# Second Hub\n\nText.\n', encoding='utf-8')
    (item,) = plan_links(src, [('Loose Note', 'Second Hub')])
    assert item.link_text == '[[hub-2|Second Hub]]'


def test_scan_then_accept_then_apply_removes_the_orphan(tmp_path):
    demo = Path(__file__).resolve().parents[1] / 'examples' / 'demo_notes'
    src = tmp_path / 'vault'
    src.mkdir()
    for path in demo.iterdir():
        (src / path.name).write_text(path.read_text(encoding='utf-8'), encoding='utf-8')
    out = tmp_path / 'out'
    run_scan(src, out, RadarSettings())

    report = (out / 'review_report.md').read_text(encoding='utf-8')
    first_item = report.index('### 1.')
    ticked = report[:first_item] + report[first_item:].replace('- [ ] Accept', '- [x] Accept', 1)
    planned = plan_links(src, parse_accepted(ticked))
    assert [item.status for item in planned] == ['add']
    apply_plan(planned)

    notes, _ = load_notes(src, RadarSettings())
    source = next(n for n in notes if n.title == planned[0].source_title)
    assert planned[0].target_title in source.outbound_links
