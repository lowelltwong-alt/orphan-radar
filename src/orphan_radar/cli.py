from __future__ import annotations

from pathlib import Path
import json
import typer

from orphan_radar.core.pipeline import run_eval, run_scan, run_status
from orphan_radar.core.settings import RadarSettings

app = typer.Typer(help='Local-first orphan-note radar for reviewable knowledge-graph maintenance.')


@app.command()
def scan(
    src: Path = typer.Option(..., '--src', help='Source folder containing .md/.txt notes.'),
    out: Path = typer.Option(Path('./radar_output'), '--out', help='Output directory.'),
    config: Path | None = typer.Option(None, '--config', help='Optional JSON settings file.'),
    allow_output_inside_source: bool = typer.Option(False, help='Allow output inside source directory. Off by default.'),
):
    settings = RadarSettings.from_json_file(config)
    summary = run_scan(src, out, settings, allow_output_inside_source=allow_output_inside_source)
    typer.echo(json.dumps(summary.__dict__, indent=2))


@app.command()
def status(
    src: Path = typer.Option(..., '--src', help='Source folder containing .md/.txt notes.'),
    config: Path | None = typer.Option(None, '--config', help='Optional JSON settings file.'),
):
    settings = RadarSettings.from_json_file(config)
    typer.echo(json.dumps(run_status(src, settings), indent=2))


@app.command()
def eval(
    src: Path = typer.Option(..., '--src', help='Source folder containing .md/.txt notes.'),
    out: Path = typer.Option(Path('./radar_eval'), '--out', help='Output directory.'),
    config: Path | None = typer.Option(None, '--config', help='Optional JSON settings file.'),
    holdout: float = typer.Option(0.10, '--holdout', help='Fraction of existing links to hide (0-1).'),
    calibrate: bool = typer.Option(False, '--calibrate/--no-calibrate', help='Run random-search weight calibration on the reconstruction proxy.'),
    trials: int = typer.Option(40, '--trials', help='Number of weight vectors to try when calibrating.'),
):
    settings = RadarSettings.from_json_file(config)
    typer.echo(json.dumps(run_eval(src, out, settings, holdout_ratio=holdout, calibrate=calibrate, trials=trials), indent=2))


@app.command()
def apply(
    src: Path = typer.Option(..., '--src', help='Source folder containing .md/.txt notes.'),
    report: Path = typer.Option(..., '--report', help='A review_report.md with accepted items ticked.'),
    write: bool = typer.Option(False, '--write/--dry-run', help='Write the links. Without this, only show the plan.'),
    config: Path | None = typer.Option(None, '--config', help='Optional JSON settings file.'),
):
    """Append links a reviewer ticked Accept in the report to their source notes."""
    from orphan_radar.review.apply import apply_plan, parse_accepted, plan_links

    settings = RadarSettings.from_json_file(config)
    planned = plan_links(src, parse_accepted(report.read_text(encoding='utf-8')), settings)
    changed = apply_plan(planned) if write else []
    typer.echo(json.dumps({
        'mode': 'write' if write else 'dry-run',
        'accepted': len(planned),
        'to_add': sum(1 for item in planned if item.status == 'add'),
        'files_changed': [str(path) for path in changed],
        'items': [
            {'source': item.source_title, 'target': item.target_title, 'status': item.status, 'link': item.link_text}
            for item in planned
        ],
    }, indent=2))


@app.command()
def lineage():
    typer.echo('Hubs route attention. Specific links reduce uncertainty. Review keeps the graph honest.')
    typer.echo('Lineage: PageRank-style graph authority + Shannon-style uncertainty reduction + human curation.')


if __name__ == '__main__':
    app()
