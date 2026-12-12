"""Public receipt rendering must work without loading a country model or data."""

import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / "docs/book/validation/reform_impacts_dashboard.py"
FIXTURES = ROOT / "policyengine_uk/tests/microsimulation/reforms_config.yaml"
LOGO = ROOT / "docs/book/logo.png"


def renderer():
    spec = importlib.util.spec_from_file_location("receipt_dashboard", HELPER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_all_public_records_and_metadata_survive_in_source_order():
    source = yaml.safe_load(FIXTURES.read_text())
    archive = renderer().load_archive(FIXTURES)
    assert len(archive["reforms"]) == 8
    assert sum(len(r["records"]) for r in archive["reforms"]) == 50
    assert archive["dataset"] == source["dataset"]
    for original, reform in zip(source["reforms"], archive["reforms"], strict=True):
        assert reform["name"] == original["name"]
        assert reform["current"] == {
            k: v for k, v in original.items() if k != "receipts"
        }
        assert [r["raw"] for r in reform["records"]] == original["receipts"]
        assert [r["position"] for r in reform["records"]] == list(
            range(1, len(original["receipts"]) + 1)
        )


def test_numeric_precision_and_current_target_are_separate():
    archive = renderer().load_archive(FIXTURES)
    first = archive["reforms"][0]
    higher = archive["reforms"][1]
    assert first["current"]["expected_impact"] == 7.1
    assert first["records"][-1]["value"] == 7.115
    assert higher["records"][-1]["value_text"] == "4.490"
    html = renderer().render_markdown(archive)
    assert "7.115" in html and "4.490" in html
    assert "0.42" in html and "13000" in html


def test_legacy_vat_has_its_own_parameters_and_source_commit():
    archive = renderer().load_archive(FIXTURES)
    legacy = archive["reforms"][6]["records"][1]
    assert legacy["value"] == 17.3
    assert legacy["value_field"] == "expected_impact"
    assert legacy["raw"]["parameters"] == {"gov.hmrc.vat.standard_rate": 0.22}
    assert legacy["raw"]["source_commit"] == "98ab77093b0f48e4cb50677c2c9403a5533631f9"
    assert "model" not in legacy["raw"] and "data" not in legacy["raw"]
    html = renderer().render_markdown(archive)
    assert legacy["raw"]["source_commit"] in html
    assert "Legacy fixture target" in html


def sample():
    return {
        "dataset": {"revision": "current-only"},
        "reforms": [
            {
                "name": "<script>unsafe</script>",
                "expected_impact": 9,
                "parameters": {"current.parameter": 2029},
                "receipts": [
                    {"impact": -0.123456789, "model": "same", "data": "A"},
                    {"impact": 0, "model": "same", "data": "B"},
                    {"impact": 0, "model": "same", "data": "B"},
                    {"expected_impact": 1.5, "parameters": {"old": 3}},
                ],
            }
        ],
    }


def test_duplicates_sign_zero_and_missing_history_are_not_rewritten():
    source = sample()
    before = copy.deepcopy(source)
    archive = renderer().normalise_config(source)
    records = archive["reforms"][0]["records"]
    assert [r["value"] for r in records] == [-0.123456789, 0, 0, 1.5]
    assert records[1]["raw"] == records[2]["raw"]
    assert all("period" not in r["raw"] for r in records)
    assert all("parameters" not in r["raw"] for r in records[:3])
    assert source == before
    html = renderer().render_markdown(archive)
    assert "-0.123456789" in html
    assert "Not recorded" in html
    assert "<script>unsafe</script>" not in html
    assert "&lt;script&gt;unsafe&lt;/script&gt;" in html


def test_tables_and_charts_work_without_javascript_or_hover():
    archive = renderer().load_archive(FIXTURES)
    markdown = renderer().render_markdown(archive)
    charts = renderer().render_charts(archive, LOGO)
    assert markdown.count(":::{table}") == 8
    assert markdown.count("| Source order |") == 8
    assert len(charts) == 8
    for index, chart in enumerate(charts, 1):
        assert 'role="img"' in chart and "<desc" in chart
        assert f"receipt-chart-{index}-title" in chart
        assert "Source order" in chart
    assert "<script" not in markdown
    for reform, chart in zip(archive["reforms"], charts, strict=True):
        for record in reform["records"]:
            assert record["value_text"] in markdown
            assert record["value_text"] in chart


@pytest.mark.parametrize("value", [float("nan"), float("inf"), True])
def test_non_numeric_or_non_finite_values_are_rejected(value):
    source = sample()
    source["reforms"][0]["receipts"][0]["impact"] = value
    with pytest.raises(ValueError, match="finite"):
        renderer().normalise_config(source)


def test_pure_file_render_with_model_data_and_network_unavailable():
    code = """
import importlib.abc, importlib.util, json, socket, sys
from pathlib import Path
class NoModelOrData(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {
            'policyengine_uk', 'policyengine_core', 'policyengine',
            'huggingface_hub', 'h5py', 'datasets', 'requests', 'urllib'
        }:
            raise AssertionError('Forbidden import: ' + fullname)
sys.meta_path.insert(0, NoModelOrData())
def no_network(*args, **kwargs):
    raise AssertionError('Network is unavailable')
socket.socket = no_network
helper, fixtures, logo = map(Path, sys.argv[1:])
spec = importlib.util.spec_from_file_location('public_receipt_view', helper)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
archive = module.load_archive(fixtures)
markdown = module.render_markdown(archive)
assert sum(len(r['records']) for r in archive['reforms']) == 50
assert markdown.count(':::{table}') == 8
assert len(module.render_charts(archive, logo)) == 8
assert not any(k.startswith('policyengine') for k in sys.modules)
print(json.dumps({'records': 50, 'model_imports': 0, 'network_calls': 0}))
"""
    result = subprocess.run(
        [sys.executable, "-I", "-B", "-c", code, str(HELPER), str(FIXTURES), str(LOGO)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(result.stdout)["records"] == 50


def test_notebook_navigation_and_file_loading_contract():
    config = yaml.safe_load((ROOT / "myst.yml").read_text())
    notebook = "docs/book/validation/reform-impacts-receipts.ipynb"
    entries = [
        c for section in config["project"]["toc"] for c in section.get("children", [])
    ]
    assert {"file": notebook} in entries
    nb = json.loads((ROOT / notebook).read_text())
    code = "\n".join(
        "".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"
    )
    assert "spec_from_file_location" in code
    assert "policyengine_uk import" not in code
    assert all(c.get("outputs") for c in nb["cells"] if c["cell_type"] == "code")
    static = next(c for c in nb["cells"] if c.get("id") == "static-public-archive")
    assert "".join(static["source"]) == renderer().render_markdown(
        renderer().load_archive(FIXTURES)
    )


def test_notebook_chart_outputs_name_each_reform_and_link_its_table():
    """Check emitted consumer HTML, not SVG-only or ignored notebook alt metadata."""
    from html.parser import HTMLParser
    import base64
    import xml.etree.ElementTree as ET

    class ChartDocument(HTMLParser):
        def __init__(self):
            super().__init__()
            self.images = []
            self.caption_ids = []
            self.links = []
            self.caption_text = []
            self.in_caption = False

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "img":
                self.images.append(attrs)
            if tag == "figcaption":
                self.caption_ids.append(attrs["id"])
                self.in_caption = True
            if tag == "a":
                self.links.append(attrs)

        def handle_endtag(self, tag):
            if tag == "figcaption":
                self.in_caption = False

        def handle_data(self, text):
            if self.in_caption:
                self.caption_text.append(text)

    archive = renderer().load_archive(FIXTURES)
    nb = json.loads(
        (ROOT / "docs/book/validation/reform-impacts-receipts.ipynb").read_text()
    )
    outputs = [
        output
        for cell in nb["cells"]
        if cell["cell_type"] == "code"
        for output in cell["outputs"]
        if output["output_type"] == "display_data"
    ]
    assert len(outputs) == 8
    assert all("text/html" in output["data"] for output in outputs)
    for index, (reform, output, expected) in enumerate(
        zip(
            archive["reforms"],
            outputs,
            renderer().render_chart_outputs(archive, LOGO),
            strict=True,
        ),
        1,
    ):
        html = "".join(output["data"]["text/html"])
        assert html == expected
        assert "<style" not in html and "<body" not in html
        document = ChartDocument()
        document.feed(html)
        assert len(document.images) == 1
        image = document.images[0]
        assert reform["name"] in image["alt"]
        assert f"receipt table {index}" in image["alt"]
        assert image["aria-describedby"] in document.caption_ids
        assert reform["name"] in "".join(document.caption_text)
        assert any(
            link["href"].endswith(f"#receipt-table-{index}") for link in document.links
        )
        assert "<script" not in html
        svg = ET.fromstring(base64.b64decode(image["src"].split(",", 1)[1]))
        points = [
            node.text
            for node in svg.iter()
            if node.tag.rsplit("}", 1)[-1] == "title"
            and node.text
            and node.text.startswith("Record ")
        ]
        assert points == [
            f"Record {record['position']}: {record['value_text']} £bn; {record['value_field']}"
            for record in reform["records"]
        ]
