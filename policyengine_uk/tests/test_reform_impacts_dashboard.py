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
if not HELPER.is_file():
    # The release workflow tests the installed wheel, which has no docs.
    pytest.skip(
        "an installed package holds neither myst.yml nor the docs",
        allow_module_level=True,
    )


def renderer():
    spec = importlib.util.spec_from_file_location("receipt_dashboard", HELPER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_all_public_records_and_metadata_survive_in_source_order():
    source = yaml.safe_load(FIXTURES.read_text())
    archive = renderer().load_archive(FIXTURES)
    assert len(archive["reforms"]) == len(source["reforms"])
    assert sum(len(r["records"]) for r in archive["reforms"]) == sum(
        len(r["receipts"]) for r in source["reforms"]
    )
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
    source = yaml.safe_load(FIXTURES.read_text())
    assert (
        first["current"]["expected_impact"] == source["reforms"][0]["expected_impact"]
    )
    assert (
        first["records"][-1]["value"] == source["reforms"][0]["receipts"][-1]["impact"]
    )
    assert (
        higher["records"][-1]["value"] == source["reforms"][1]["receipts"][-1]["impact"]
    )
    html = renderer().render_markdown(archive)
    for reform in archive["reforms"]:
        assert all(record["value_text"] in html for record in reform["records"])
        assert all(
            str(value) in html for value in reform["current"]["parameters"].values()
        )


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
    expected = len(archive["reforms"])
    assert markdown.count(":::{table}") == expected
    assert markdown.count("| Source order |") == expected
    assert len(charts) == expected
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
import yaml
source = yaml.safe_load(fixtures.read_text())
records = sum(len(r['records']) for r in archive['reforms'])
assert records == sum(len(r['receipts']) for r in source['reforms'])
assert markdown.count(':::{table}') == len(source['reforms'])
assert len(module.render_charts(archive, logo)) == len(source['reforms'])
assert not any(k.startswith('policyengine') for k in sys.modules)
print(json.dumps({'records': records, 'model_imports': 0, 'network_calls': 0}))
"""
    result = subprocess.run(
        [sys.executable, "-I", "-B", "-c", code, str(HELPER), str(FIXTURES), str(LOGO)],
        capture_output=True,
        text=True,
        check=True,
    )
    source = yaml.safe_load(FIXTURES.read_text())
    assert json.loads(result.stdout)["records"] == sum(
        len(reform["receipts"]) for reform in source["reforms"]
    )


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
    assert len(outputs) == len(archive["reforms"])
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


def _appended_public_archive(tmp_path):
    """Reuse a real published receipt, never invent a new fiscal measurement."""
    text = FIXTURES.read_text()
    lines = text.splitlines(keepends=True)
    root = {key.value: value for key, value in yaml.compose(text).value}
    first = {key.value: value for key, value in root["reforms"].value[0].value}
    receipts = first["receipts"]
    block = lines[receipts.value[0].start_mark.line : receipts.value[1].start_mark.line]
    lines[receipts.end_mark.line : receipts.end_mark.line] = block
    path = tmp_path / "reforms_config.yaml"
    path.write_text("".join(lines))
    return path


def test_public_model_labels_keep_complete_original_metadata():
    labels = {
        receipt["model"]
        for reform in yaml.safe_load(FIXTURES.read_text())["reforms"]
        for receipt in reform["receipts"]
        if "model" in receipt
    }
    for label in labels:
        assert not label.rstrip().endswith(","), label
        assert label.count("(") == label.count(")"), label
    for suffix in (
        "#1205, 2025-07-11)",
        "#1231, 2025-07-15)",
        "#1396, 2025-11-27)",
        "#1228, 2025-07-14)",
        "#1572, 2026-04-11)",
        "#1540, 2026-03-29)",
        "#1207, 2025-07-11)",
    ):
        assert any(label.endswith(suffix) for label in labels), suffix


def test_appended_public_receipt_refreshes_tables_and_saved_charts(tmp_path):
    dashboard = renderer()
    config = _appended_public_archive(tmp_path)
    notebook = tmp_path / "receipts.ipynb"
    original = ROOT / "docs/book/validation/reform-impacts-receipts.ipynb"
    before = original.read_bytes()
    notebook.write_bytes(before)
    with pytest.raises(ValueError, match="reform_impacts_dashboard.py --refresh"):
        dashboard.check_notebook(config, notebook, LOGO)

    dashboard.refresh_notebook(config, notebook, LOGO)
    dashboard.check_notebook(config, notebook, LOGO)
    archive = dashboard.load_archive(config)
    original_archive = dashboard.load_archive(FIXTURES)
    records = archive["reforms"][0]["records"]
    assert len(records) == len(original_archive["reforms"][0]["records"]) + 1
    assert records[-1]["raw"] == original_archive["reforms"][0]["records"][0]["raw"]
    assert (
        records[-1]["value_text"]
        == original_archive["reforms"][0]["records"][0]["value_text"]
    )

    nb = json.loads(notebook.read_text())
    static = next(c for c in nb["cells"] if c.get("id") == "static-public-archive")
    assert "".join(static["source"]) == dashboard.render_markdown(archive)
    cell = next(c for c in nb["cells"] if c.get("id") == "public-file-render")
    assert ["".join(o["data"]["text/html"]) for o in cell["outputs"]] == (
        dashboard.render_chart_outputs(archive, LOGO)
    )
    assert cell["execution_count"] is None
    assert "execution" not in cell["metadata"]
    cell["outputs"][0]["data"]["text/html"] = ["stale chart output"]
    notebook.write_text(json.dumps(nb))
    with pytest.raises(ValueError, match="reform_impacts_dashboard.py --refresh"):
        dashboard.check_notebook(config, notebook, LOGO)
    dashboard.refresh_notebook(config, notebook, LOGO)
    refreshed = notebook.read_bytes()
    dashboard.refresh_notebook(config, notebook, LOGO)
    assert notebook.read_bytes() == refreshed
    assert original.read_bytes() == before


def test_refresh_cli_is_model_free_and_reports_stale_snapshots(tmp_path):
    config = _appended_public_archive(tmp_path)
    notebook = tmp_path / "receipts.ipynb"
    notebook.write_bytes(
        (ROOT / "docs/book/validation/reform-impacts-receipts.ipynb").read_bytes()
    )
    code = """
import importlib.abc, runpy, socket, sys
class NoModelOrData(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {
            'policyengine_uk', 'policyengine_core', 'policyengine',
            'huggingface_hub', 'h5py', 'datasets', 'requests'
        }:
            raise AssertionError('Forbidden import: ' + fullname)
sys.meta_path.insert(0, NoModelOrData())
def no_network(*args, **kwargs):
    raise AssertionError('Network is unavailable')
socket.socket = no_network
helper = sys.argv.pop(1)
runpy.run_path(helper, run_name='__main__')
"""
    args = [
        sys.executable,
        "-I",
        "-B",
        "-c",
        code,
        str(HELPER),
        "--config",
        str(config),
        "--notebook",
        str(notebook),
        "--logo",
        str(LOGO),
    ]
    stale = subprocess.run([*args, "--check"], capture_output=True, text=True)
    assert stale.returncode == 1
    assert "reform_impacts_dashboard.py --refresh" in stale.stderr
    subprocess.run([*args, "--refresh"], capture_output=True, text=True, check=True)
    subprocess.run([*args, "--check"], capture_output=True, text=True, check=True)


def test_update_refresh_preserves_dry_run_and_custom_config_isolation(
    tmp_path, monkeypatch
):
    dashboard = renderer()
    canonical = tmp_path / "reforms_config.yaml"
    canonical.write_bytes(FIXTURES.read_bytes())
    notebook = tmp_path / "receipts.ipynb"
    original = (
        ROOT / "docs/book/validation/reform-impacts-receipts.ipynb"
    ).read_bytes()
    notebook.write_bytes(original)
    monkeypatch.setattr(dashboard, "FIXTURE_PATH", canonical)
    monkeypatch.setattr(dashboard, "NOTEBOOK_PATH", notebook)
    monkeypatch.setattr(dashboard, "LOGO_PATH", LOGO)
    assert not dashboard.refresh_after_update(canonical, dry_run=True)
    assert not dashboard.refresh_after_update(tmp_path / "custom.yaml")
    assert notebook.read_bytes() == original
    assert dashboard.refresh_after_update(canonical)
    dashboard.check_notebook(canonical, notebook, LOGO)


def test_yaml_numeric_lexemes_survive_rendering(tmp_path):
    """Controlled display-only example, not a new public financial receipt."""
    path = tmp_path / "lexical-example.yaml"
    path.write_text(
        "dataset: {}\nreforms:\n- name: Display precision example\n"
        "  receipts:\n  - impact: 4.490\n"
    )
    dashboard = renderer()
    archive = dashboard.load_archive(path)
    assert archive["reforms"][0]["records"][0]["value_text"] == "4.490"
    assert "4.490" in dashboard.render_markdown(archive)
    assert "4.490" in dashboard.render_charts(archive, LOGO)[0]


def _isolated_refresh_defaults(dashboard, tmp_path, monkeypatch):
    canonical = tmp_path / "canonical.yaml"
    canonical.write_bytes(FIXTURES.read_bytes())
    custom = _appended_public_archive(tmp_path)
    notebook = tmp_path / "canonical.ipynb"
    notebook.write_bytes(
        (ROOT / "docs/book/validation/reform-impacts-receipts.ipynb").read_bytes()
    )
    monkeypatch.setattr(dashboard, "FIXTURE_PATH", canonical)
    monkeypatch.setattr(dashboard, "NOTEBOOK_PATH", notebook)
    monkeypatch.setattr(dashboard, "LOGO_PATH", LOGO)
    return canonical, custom, notebook


@pytest.mark.parametrize(
    "destination", ["omitted", "canonical", "canonical_alias", "canonical_hardlink"]
)
def test_custom_refresh_api_rejects_default_or_canonical_notebook(
    tmp_path, monkeypatch, destination
):
    dashboard = renderer()
    canonical, custom, notebook = _isolated_refresh_defaults(
        dashboard, tmp_path, monkeypatch
    )
    paths = (canonical, custom, notebook)
    before = {path: path.read_bytes() for path in paths}
    kwargs = {}
    if destination == "canonical":
        kwargs["notebook_path"] = notebook
    elif destination == "canonical_alias":
        alias = tmp_path / "canonical-alias.ipynb"
        alias.symlink_to(notebook)
        kwargs["notebook_path"] = alias
    elif destination == "canonical_hardlink":
        alias = tmp_path / "canonical-hardlink.ipynb"
        alias.hardlink_to(notebook)
        kwargs["notebook_path"] = alias
    with pytest.raises(ValueError, match="explicit noncanonical notebook"):
        dashboard.refresh_notebook(custom, **kwargs)
    assert {path: path.read_bytes() for path in paths} == before


@pytest.mark.parametrize(
    "destination", ["omitted", "canonical", "canonical_alias", "canonical_hardlink"]
)
def test_custom_refresh_cli_rejects_default_or_canonical_notebook(
    tmp_path, monkeypatch, capsys, destination
):
    dashboard = renderer()
    canonical, custom, notebook = _isolated_refresh_defaults(
        dashboard, tmp_path, monkeypatch
    )
    paths = (canonical, custom, notebook)
    before = {path: path.read_bytes() for path in paths}
    args = [str(HELPER), "--config", str(custom), "--refresh"]
    if destination == "canonical":
        args += ["--notebook", str(notebook)]
    elif destination == "canonical_alias":
        alias = tmp_path / "canonical-alias.ipynb"
        alias.symlink_to(notebook)
        args += ["--notebook", str(alias)]
    elif destination == "canonical_hardlink":
        alias = tmp_path / "canonical-hardlink.ipynb"
        alias.hardlink_to(notebook)
        args += ["--notebook", str(alias)]
    monkeypatch.setattr(sys, "argv", args)
    with pytest.raises(SystemExit) as error:
        dashboard.main()
    assert error.value.code == 1
    assert "explicit noncanonical notebook" in capsys.readouterr().err
    assert {path: path.read_bytes() for path in paths} == before


@pytest.mark.parametrize("appended", [False, True])
def test_custom_check_without_destination_is_read_only(tmp_path, monkeypatch, appended):
    dashboard = renderer()
    canonical, custom, notebook = _isolated_refresh_defaults(
        dashboard, tmp_path, monkeypatch
    )
    if not appended:
        custom.write_bytes(canonical.read_bytes())
    paths = (canonical, custom, notebook)
    before = {path: path.read_bytes() for path in paths}

    def reject_write(*args, **kwargs):
        raise AssertionError("Read-only check attempted a write")

    with monkeypatch.context() as read_only:
        read_only.setattr(Path, "write_text", reject_write)
        read_only.setattr(Path, "write_bytes", reject_write)
        if appended:
            with pytest.raises(ValueError, match="Receipt snapshot is stale"):
                dashboard.check_notebook(custom)
        else:
            dashboard.check_notebook(custom)
    assert {path: path.read_bytes() for path in paths} == before
