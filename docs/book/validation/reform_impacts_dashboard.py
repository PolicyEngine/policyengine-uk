"""Render the public reform receipt archive; no model or dataset is loaded."""

import argparse
import base64
from copy import deepcopy
from html import escape
import json
import math
from pathlib import Path

import yaml

# PolicyEngine --chart-1 (teal); --text-primary (slate).
CHART_COLOUR = "#319795"
TEXT_COLOUR = "#344054"

ROOT = Path(__file__).resolve().parents[3]
FIXTURE_PATH = ROOT / "policyengine_uk/tests/microsimulation/reforms_config.yaml"
NOTEBOOK_PATH = ROOT / "docs/book/validation/reform-impacts-receipts.ipynb"
LOGO_PATH = ROOT / "docs/book/logo.png"
REFRESH_COMMAND = (
    "uv run python docs/book/validation/reform_impacts_dashboard.py --refresh"
)


def normalise_config(config):
    """Keep source order and raw metadata, separate from current fixture context."""
    reforms = []
    for fixture in config["reforms"]:
        records = []
        for position, raw in enumerate(fixture["receipts"], 1):
            field = "impact" if "impact" in raw else "expected_impact"
            value = raw[field]
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                raise ValueError("Receipt values must be finite numbers")
            records.append(
                {
                    "position": position,
                    "value": value,
                    "value_text": str(value),
                    "value_field": field,
                    "raw": deepcopy(raw),
                }
            )
        reforms.append(
            {
                "name": fixture["name"],
                "current": deepcopy(
                    {k: v for k, v in fixture.items() if k != "receipts"}
                ),
                "records": records,
            }
        )
    return {"dataset": deepcopy(config["dataset"]), "reforms": reforms}


def load_archive(path):
    """Read public YAML and retain the original numeric scalar text for display."""
    text = Path(path).read_text()
    archive = normalise_config(yaml.safe_load(text))
    # safe_load supplies numeric values; compose preserves lexical precision, e.g.4.490.
    root = {key.value: value for key, value in yaml.compose(text).value}
    for reform, fixture in zip(archive["reforms"], root["reforms"].value, strict=True):
        fields = {key.value: value for key, value in fixture.value}
        for record, receipt in zip(
            reform["records"], fields["receipts"].value, strict=True
        ):
            scalars = {key.value: value for key, value in receipt.value}
            record["value_text"] = scalars[record["value_field"]].value
    return archive


def _text(value):
    return escape(str(value), quote=True)


def _record_field(raw, key):
    if key not in raw:
        return "Not recorded"
    value = raw[key]
    text = (
        json.dumps(value, ensure_ascii=False)
        if isinstance(value, (dict, list))
        else str(value)
    )
    # Literal code prevents MyST interpreting #issue and parameter-index syntax.
    delimiter = chr(96)
    while delimiter in text:
        delimiter += chr(96)
    return delimiter + " " + text.replace("\n", " ") + " " + delimiter


def _chart(reform, index, logo):
    """A static chart: ordinal source positions, never an inferred time axis."""
    records = reform["records"]
    if not records:
        return "<p>No historical records.</p>"
    width, height = 720, 270
    left, right, top, bottom = 72, 680, 24, 184
    values = [record["value"] for record in records]
    low, high = min(0, *values), max(0, *values)
    span = high - low or 1
    low -= span * 0.12
    high += span * 0.12

    def y(value):
        return bottom - (value - low) / (high - low) * (bottom - top)

    chart_id = f"receipt-chart-{index}"
    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" '
        f'aria-labelledby="{chart_id}-title {chart_id}-desc" '
        f'style="font-family:Inter,Arial,sans-serif;font-size:12px;fill:{TEXT_COLOUR}">',
        f'<title id="{chart_id}-title">{_text(reform["name"])}: recorded values</title>',
        f'<desc id="{chart_id}-desc">Source order, not chronology. '
        "Values in billions of pounds. Circles are impact records; diamonds are "
        "legacy fixture targets. Every value and its metadata appears in the table."
        "</desc>",
        '<rect width="720" height="270" fill="white"/>',
        f'<text x="360" y="14" text-anchor="middle" font-weight="600">{_text(reform["name"])}</text>',
        f'<path d="M{left} {top}V{bottom}H{right}" fill="none" stroke="{TEXT_COLOUR}"/>',
        f'<path d="M{left} {y(0):.2f}H{right}" stroke="{TEXT_COLOUR}" '
        'stroke-dasharray="4 4" opacity="0.4"/>',
        f'<text x="{left - 8}" y="{y(0) + 4:.2f}" text-anchor="end">0</text>',
        f'<text x="16" y="{top + 10}">£bn</text>',
        '<text x="376" y="224" text-anchor="middle">Source order (not time)</text>',
    ]
    for record in records:
        x = left + record["position"] * (right - left) / (len(records) + 1)
        cy = y(record["value"])
        title = f"Record {record['position']}: {record['value_text']} £bn; {record['value_field']}"
        if record["value_field"] == "expected_impact":
            shape = (
                f'<path d="M{x:.2f} {cy - 6:.2f}l6 6-6 6-6-6Z" '
                f'fill="white" stroke="{CHART_COLOUR}" stroke-width="2">'
            )
            closing = "</path>"
        else:
            shape = f'<circle cx="{x:.2f}" cy="{cy:.2f}" r="5" fill="{CHART_COLOUR}">'
            closing = "</circle>"
        parts += [
            shape + f"<title>{_text(title)}</title>" + closing,
            f'<text x="{x:.2f}" y="{cy - 12:.2f}" text-anchor="middle">'
            f"{_text(record['value_text'])}</text>",
            f'<text x="{x:.2f}" y="{bottom + 18}" text-anchor="middle">'
            f"{record['position']}</text>",
        ]
    parts.append(
        '<text x="72" y="254">Circles: impact records. Diamond: legacy fixture target. Full metadata in tables.</text>'
    )
    parts.append(
        f'<image href="data:image/png;base64,{logo}" x="630" y="202" '
        'width="70" height="25" aria-hidden="true"/>'
    )
    return "".join(parts) + "</svg>"


def render_charts(archive, logo_path):
    """Static SVG image outputs; their values are also in native Markdown tables."""
    logo = base64.b64encode(Path(logo_path).read_bytes()).decode("ascii")
    return [
        _chart(reform, index, logo)
        for index, reform in enumerate(archive["reforms"], 1)
    ]


def render_chart_outputs(archive, logo_path):
    """Name the actual HTML image; MyST ignores SVG MIME alt metadata."""
    outputs = []
    for index, (reform, svg) in enumerate(
        zip(archive["reforms"], render_charts(archive, logo_path), strict=True), 1
    ):
        name = _text(reform["name"])
        svg = svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
        caption_id = f"receipt-chart-caption-{index}"
        image = base64.b64encode(svg.encode("utf-8")).decode("ascii")
        alt = (
            f"{name}. Recorded values in source order, not chronology. "
            f"Equivalent data: receipt table {index}, {name}."
        )
        # MyST inserts HTML MIME into the page; styles must stay on this figure.
        outputs.append(
            f'<figure class="receipt-chart-output" aria-labelledby="{caption_id}" '
            'style="margin:0">'
            f'<figcaption id="{caption_id}" style="font-size:14px;margin:0 0 4px">'
            f'<a href="../reform-impacts-receipts/#receipt-table-{index}" target="_parent">'
            f"Equivalent receipt table {index}: {name}</a></figcaption>"
            f'<img src="data:image/svg+xml;base64,{image}" width="720" height="270" '
            'style="display:block;max-width:100%;height:auto" '
            f'alt="{alt}" aria-describedby="{caption_id}">'
            "</figure>"
        )
    return outputs


def _code_json(value):
    # Lossless JSON escapes keep literal HTML out of Markdown source code blocks.
    return (
        json.dumps(value, ensure_ascii=False, indent=2)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )


def render_markdown(archive):
    """Native MyST tables, available in server-rendered HTML without JavaScript."""
    parts = [
        "## Current fixture context\n\n",
        "The current runner evaluates the change in weighted gov_balance in 2029 "
        "(£bn). This is current fixture context, not independently established "
        "historical periods or counterfactuals. This page runs no simulations.\n\n",
        "### Current dataset declaration\n\n",
        "These pins are not filled into historical records.\n\n",
        "~~~json\n" + _code_json(archive["dataset"]) + "\n~~~\n\n",
    ]
    for index, reform in enumerate(archive["reforms"], 1):
        parts += [
            f"## {_text(reform['name'])}\n\n",
            "Original fixture label. Interpret it using the current parameter "
            "settings below, not as a precise historical counterfactual.\n\n",
            "### Current target and parameter settings\n\n",
            "~~~json\n" + _code_json(reform["current"]) + "\n~~~\n\n",
            "### Historical records\n\n",
            "Source order is not chronology. Missing metadata stays **Not recorded**. "
            "Periods, parameters and counterfactuals are not inferred from "
            "current settings or from version strings.\n\n",
            f":::"
            + "{table} "
            + _text(reform["name"])
            + f": all {len(reform['records'])} source records (£bn)\n"
            + f":label: receipt-table-{index}\n\n",
            "| Source order | Record type / field | Value (£bn) | Recorded model | "
            "Recorded data | Recorded period | Recorded parameters | Source commit |\n",
            "| --- | --- | --- | --- | --- | --- | --- | --- |\n",
        ]
        for record in reform["records"]:
            raw = record["raw"]
            kind = (
                "Impact record (impact)"
                if record["value_field"] == "impact"
                else "Legacy fixture target (expected_impact)"
            )
            cells = [str(record["position"]), kind, record["value_text"]]
            cells += [
                _record_field(raw, key).replace("\n", " ")
                for key in ("model", "data", "period", "parameters", "source_commit")
            ]
            parts.append(
                "| " + " | ".join(c.replace("|", "&#124;") for c in cells) + " |\n"
            )
        parts += [
            "\n:::\n\n",
            "### All recorded fields\n\n",
            "The JSON below retains every source field, including legacy fields. "
            "Numbers here use JSON normalization; table and chart labels preserve "
            "the original YAML numeric scalar text, including trailing zeros.\n\n",
            "~~~json\n"
            + _code_json([r["raw"] for r in reform["records"]])
            + "\n~~~\n\n",
        ]
    return "".join(parts)


def _snapshot_parts(config_path, logo_path):
    archive = load_archive(config_path)
    return render_markdown(archive), render_chart_outputs(archive, logo_path)


def check_notebook(config_path=None, notebook_path=None, logo_path=None):
    """Check both saved tables and chart outputs without executing the notebook."""
    config_path = Path(config_path) if config_path is not None else FIXTURE_PATH
    notebook_path = Path(notebook_path) if notebook_path is not None else NOTEBOOK_PATH
    logo_path = Path(logo_path) if logo_path is not None else LOGO_PATH
    notebook = json.loads(notebook_path.read_text())
    markdown, charts = _snapshot_parts(config_path, logo_path)
    static = next(
        c for c in notebook["cells"] if c.get("id") == "static-public-archive"
    )
    code = next(c for c in notebook["cells"] if c.get("id") == "public-file-render")
    outputs = code.get("outputs", [])
    saved_charts = [
        "".join(output.get("data", {}).get("text/html", []))
        for output in outputs
        if output.get("output_type") == "display_data"
    ]
    if (
        "".join(static["source"]) != markdown
        or saved_charts != charts
        or len(outputs) != len(charts)
    ):
        raise ValueError(
            "Receipt snapshot is stale. Run "
            + REFRESH_COMMAND
            + " (pass --config, --notebook and --logo for custom paths)."
        )


def refresh_notebook(config_path=None, notebook_path=None, logo_path=None):
    """Refresh outputs; custom archives require an explicit isolated notebook."""
    config_path = Path(config_path) if config_path is not None else FIXTURE_PATH
    destination = Path(notebook_path) if notebook_path is not None else None
    if config_path.resolve() != FIXTURE_PATH.resolve() and (
        destination is None
        or destination.resolve() == NOTEBOOK_PATH.resolve()
        or (
            destination.exists()
            and NOTEBOOK_PATH.exists()
            and destination.samefile(NOTEBOOK_PATH)
        )
    ):
        raise ValueError(
            "Custom configs require an explicit noncanonical notebook destination "
            "(--notebook PATH)."
        )
    notebook_path = destination if destination is not None else NOTEBOOK_PATH
    logo_path = Path(logo_path) if logo_path is not None else LOGO_PATH
    notebook = json.loads(notebook_path.read_text())
    markdown, charts = _snapshot_parts(config_path, logo_path)
    static = next(
        c for c in notebook["cells"] if c.get("id") == "static-public-archive"
    )
    code = next(c for c in notebook["cells"] if c.get("id") == "public-file-render")
    static["source"] = markdown.splitlines(keepends=True)
    code["outputs"] = [
        {"output_type": "display_data", "data": {"text/html": [chart]}, "metadata": {}}
        for chart in charts
    ]
    # Rendering stored HTML is not a notebook-kernel execution.
    code["execution_count"] = None
    code.setdefault("metadata", {}).pop("execution", None)
    notebook_path.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n")


def refresh_after_update(config_path, *, dry_run=False):
    """Only the canonical archive update refreshes the published notebook."""
    if dry_run or Path(config_path).resolve() != FIXTURE_PATH.resolve():
        return False
    refresh_notebook(config_path)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument(
        "--refresh", action="store_true", help="Refresh saved tables and charts"
    )
    action.add_argument(
        "--check", action="store_true", help="Fail when saved outputs are stale"
    )
    parser.add_argument("--config", type=Path, default=FIXTURE_PATH)
    parser.add_argument(
        "--notebook",
        type=Path,
        default=None,
        help="Custom refresh needs an isolated destination; check is read-only",
    )
    parser.add_argument("--logo", type=Path, default=LOGO_PATH)
    args = parser.parse_args()
    try:
        operation = refresh_notebook if args.refresh else check_notebook
        operation(args.config, args.notebook, args.logo)
    except (OSError, ValueError) as error:
        parser.exit(1, str(error) + "\n")


if __name__ == "__main__":
    main()
