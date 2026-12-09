"""Write accepted link suggestions back into the source notes.

``scan`` never changes a source file. This module is the one place that does,
and only when the caller asks for it. The flow is:

1. Run ``scan`` and open ``review_report.md``.
2. Tick ``[x] Accept`` on the suggestions worth keeping.
3. Run ``apply`` to see what would change, then again with ``--write``.

Only items a person ticked are considered. Each accepted link is appended as
one bullet under a ``## Related`` heading at the end of the source note. No
existing line is edited or removed, so undoing an apply is deleting bullets.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from orphan_radar.core.settings import RadarSettings
from orphan_radar.ingest.loader import load_notes
from orphan_radar.parse.links import (
    extract_markdown_file_links,
    extract_wiki_links,
    normalize_title_key,
)

_ITEM_RE = re.compile(r'^### \d+\. \*\*(?P<source>.+?)\*\*(?: → \*\*(?P<target>.+)\*\*)?\s*$')
_ACCEPT_RE = re.compile(r'^\s*- \[[xX]\] Accept\s*$')
_HEADING_RE = re.compile(r'^#{1,6}\s')
RELATED_HEADING = '## Related'


@dataclass(frozen=True)
class PlannedLink:
    source_title: str
    target_title: str
    status: str  # 'add' | 'already_linked' | 'source_not_found' | 'target_not_found'
    source_path: Path | None = None
    link_text: str | None = None


def parse_accepted(report_text: str) -> list[tuple[str, str]]:
    """Return ``(source_title, target_title)`` for every item ticked Accept.

    Items without a target (for example a bridge candidate) are ignored: there
    is no specific link to write.
    """
    accepted: list[tuple[str, str]] = []
    current: tuple[str, str] | None = None
    for line in report_text.splitlines():
        match = _ITEM_RE.match(line)
        if match:
            target = match.group('target')
            current = (match.group('source'), target) if target else None
            continue
        if line.startswith('## ') or line.strip() == '---':
            current = None
            continue
        if current and _ACCEPT_RE.match(line) and current not in accepted:
            accepted.append(current)
    return accepted


def _link_text(target_path: Path, target_title: str) -> str:
    # Wiki links resolve by file name in most tools, so link to the file name
    # and keep the title as the visible label when the two differ.
    stem = target_path.stem
    if normalize_title_key(stem) == normalize_title_key(target_title):
        return f'[[{stem}]]'
    return f'[[{stem}|{target_title}]]'


def plan_links(source_dir: Path, accepted: list[tuple[str, str]], settings: RadarSettings | None = None) -> list[PlannedLink]:
    """Decide what each accepted item would do, without touching any file."""
    notes, _ = load_notes(source_dir, settings or RadarSettings())
    by_title = {normalize_title_key(note.title): note for note in notes}

    planned: list[PlannedLink] = []
    queued: set[tuple[str, str]] = set()
    for source_title, target_title in accepted:
        source = by_title.get(normalize_title_key(source_title))
        target = by_title.get(normalize_title_key(target_title))
        if source is None:
            planned.append(PlannedLink(source_title, target_title, 'source_not_found'))
            continue
        if target is None:
            planned.append(PlannedLink(source_title, target_title, 'target_not_found'))
            continue

        source_path = Path(source.filepath)
        target_path = Path(target.filepath)
        existing = {
            normalize_title_key(link)
            for link in extract_wiki_links(source.content) | extract_markdown_file_links(source.content)
        }
        target_keys = {normalize_title_key(target.title), normalize_title_key(target_path.stem)}
        key = (source.note_id, target.note_id)
        if existing & target_keys or key in queued:
            planned.append(PlannedLink(source_title, target_title, 'already_linked', source_path))
            continue
        queued.add(key)
        planned.append(
            PlannedLink(source_title, target_title, 'add', source_path, _link_text(target_path, target.title))
        )
    return planned


def append_links(text: str, link_texts: list[str]) -> str:
    """Return ``text`` with one bullet per link under a trailing Related heading."""
    if not link_texts:
        return text
    newline = '\r\n' if '\r\n' in text else '\n'
    lines = text.splitlines()
    while lines and not lines[-1].strip():
        lines.pop()

    # Reuse a Related section only when it is the last section of the note, so
    # new bullets never land in the middle of someone's writing.
    last_heading = next((i for i in range(len(lines) - 1, -1, -1) if _HEADING_RE.match(lines[i])), None)
    has_trailing_related = last_heading is not None and lines[last_heading].strip() == RELATED_HEADING
    if not has_trailing_related:
        lines += ['', RELATED_HEADING, ''] if lines else [RELATED_HEADING, '']
    lines += [f'- {link}' for link in link_texts]
    return newline.join(lines) + newline


def apply_plan(planned: list[PlannedLink]) -> list[Path]:
    """Write every ``add`` item to disk. Returns the files that changed."""
    by_path: dict[Path, list[str]] = {}
    for item in planned:
        if item.status == 'add' and item.source_path and item.link_text:
            by_path.setdefault(item.source_path, []).append(item.link_text)

    changed: list[Path] = []
    for path, link_texts in by_path.items():
        # newline='' keeps the note's existing line endings byte for byte.
        with path.open('r', encoding='utf-8', newline='') as handle:
            original = handle.read()
        with path.open('w', encoding='utf-8', newline='') as handle:
            handle.write(append_links(original, link_texts))
        changed.append(path)
    return changed
