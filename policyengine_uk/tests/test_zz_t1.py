import pytest
import zz_versions


def test_texts():
    pytest.fail("\n".join(f"TEXT|{v}|{l}" for v in ("without", "change", "new", "repair") for l in zz_versions.run(v, "zz_texts.py").splitlines()), pytrace=False)
