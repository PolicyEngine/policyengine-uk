"""Check that Scottish LHA source pins tolerate changing script nonces."""

import hashlib
from types import SimpleNamespace

import pytest

from policyengine_uk.utils.build_lha_published_rates import fetch


def test_scottish_lha_source_hash_ignores_script_nonces_and_checks_rates(tmp_path):
    table = b"<table><tr><td>Central Scotland</td><td>100.00</td></tr></table>"
    source = SimpleNamespace(
        id="scotland-2026",
        file="scotland-2026.html",
        parser="gov_scot",
        url="https://www.gov.scot/publications/local-housing-allowance-rates/pages/2026-to-2027/",
        sha256=hashlib.sha256(b"<script></script>" + table).hexdigest(),
    )
    path = tmp_path / source.file
    for nonce in (b"first", b"second"):
        path.write_bytes(b'<script nonce="' + nonce + b'"></script>' + table)
        assert fetch(source, tmp_path) == path

    path.write_bytes(
        b'<script nonce="second"></script>' + table.replace(b"100.00", b"100.01")
    )
    with pytest.raises(ValueError, match="has SHA-256"):
        fetch(source, tmp_path)


def test_other_lha_source_hashes_check_the_original_bytes(tmp_path):
    html = b"<script></script><table></table>"
    source = SimpleNamespace(
        id="nihe-example",
        file="nihe-example.html",
        parser="nihe",
        sha256=hashlib.sha256(html).hexdigest(),
    )
    path = tmp_path / source.file
    path.write_bytes(html)
    assert fetch(source, tmp_path) == path

    path.write_bytes(html.replace(b"<script>", b'<script nonce="changed">'))
    with pytest.raises(ValueError, match="has SHA-256"):
        fetch(source, tmp_path)
