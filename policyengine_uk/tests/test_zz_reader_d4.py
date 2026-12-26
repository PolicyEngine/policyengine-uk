"""Throwaway: the same tables as compressed lines, and families against the same families listed."""
import base64, lzma
import numpy as np
import pytest
from policyengine_uk.tests import test_zz_reader_d as A, test_zz_reader_d1 as B
from policyengine_uk.tests.test_zz_reader_d import P, Y, F, ED, fam, show
def dump(name, text): pytest.fail(f"Z {name} " + base64.b64encode(lzma.compress(text.encode())).decode(), pytrace=False)
@pytest.mark.parametrize("m,f", [(A, "test_cases"), (A, "test_axes"), (B, "test_identifiers"), (B, "test_listed_draw")])
def test_again(m, f):
    try: getattr(m, f)()
    except pytest.fail.Exception as e: t = str(e)
    dump(f, t)
RENT = {"rent": {Y: 6000}, "tenure_type": {Y: "RENT_FROM_COUNCIL"}, "region": {Y: "NORTH_WEST"}, "council_tax": {Y: 1200}}
def G(): # name: people, inputs on the family, the true families
    e = dict(employment_income=12_000)
    return {
     "unmarried couple 30/30": ({"a": P(30), "b": P(30)}, {}, [["a", "b"]]),
     "couple 35/33 + child 5": ({"a": P(35, **e), "b": P(33), "c": P(5)}, {}, [["a", "b", "c"]]),
     "couple 35/33 + 2 children, ages np.int64": ({"a": P(np.int64(35), **e), "b": P(np.int64(33)), "c": P(np.int64(5)), "d": P(np.int64(8))}, {"is_couple": {Y: True}}, [["a", "b", "c", "d"]]),
     "pensioner couple 70/68": ({"a": P(70, state_pension_reported=9000), "b": P(68)}, {}, [["a", "b"]]),
     "lone parent 40 + child 8": ({"a": P(40), "c": P(8)}, {}, [["a", "c"]]),
     "lone parent 40 + child 8 np.int64": ({"a": P(np.int64(40)), "c": P(np.int64(8))}, {}, [["a", "c"]]),
     "lone parent 40 + child 8 np.float32": ({"a": P(np.float32(40)), "c": P(np.float32(8))}, {}, [["a", "c"]]),
     "lone parent 40 + pupil 18": ({"a": P(40), "c": P(18, **ED)}, {}, [["a", "c"]]),
     "lone parent 40 + pupil 19 + child 8": ({"a": P(40), "c": P(19, **ED), "d": P(8)}, {}, [["a", "c", "d"]]),
     "lone parent 40 + child 17 then 18": ({"a": P(40), "c": {"age": {2025: 17, 2026: 18}, "current_education": {Y: "UPPER_SECONDARY"}}}, {}, [["a", "c"]]),
     "lone parent, no age entered + child 8": ({"a": P(), "c": P(8)}, {}, [["a", "c"]]),
     "couple flag np.True_": ({"a": P(30), "b": P(30)}, {"is_couple": {Y: np.True_}}, [["a", "b"]]),
     "married flag np.True_ + child": ({"a": P(30), "b": P(30), "c": P(4)}, {"is_married": {Y: np.True_}}, [["a", "b", "c"]]),
     "couple flag 1": ({"a": P(30), "b": P(30)}, {"is_couple": {Y: 1}}, [["a", "b"]]),
     "couple flag text true": ({"a": P(30), "b": P(30)}, {"is_couple": {Y: "true"}}, [["a", "b"]]),
     "relation text only, declared": ({"a": P(30), "b": P(30)}, {"relation_type": {Y: "COUPLE"}}, [["a", "b"]]),
     "declared couple + pupil 18": ({"a": P(45, **e), "b": P(44), "c": P(18, **ED)}, {"is_couple": {Y: True}}, [["a", "b", "c"]]),
     "married 2025 couple + pupil 18": ({"a": P(45, **e), "b": P(44), "c": P(18, **ED)}, {"is_married": {Y: True}}, [["a", "b", "c"]]),
     "couple, single claimant flags True/False": ({"a": P(30, is_claimant_or_partner=True), "b": P(30, is_claimant_or_partner=True)}, {}, [["a", "b"]]),
     "two unrelated 30/30": ({"a": P(30), "b": P(30)}, {}, [["a"], ["b"]]),
     "three unrelated": ({"a": P(30), "b": P(30), "c": P(30)}, {}, [["a"], ["b"], ["c"]]),
     "parent 55 + adult child 25": ({"a": P(55), "b": P(25, employment_income=40_000)}, {}, [["a"], ["b"]]),
    }
def test_truth():
    T = []
    for n, (p, f, true) in G().items():
        T.append(n + " | left out | " + show({"people": p, "benunits": {"f": f}, "households": {"h": dict(RENT)}}))
        T.append(n + " | family key omitted | " + show({"people": p, "households": {"h": dict(RENT)}}))
        T.append(n + " | listed | " + show({"people": p, "benunits": {f"f{i}": {"members": m, **(f if len(true) == 1 else {})} for i, m in enumerate(true)}, "households": {"h": {"members": list(p), **RENT}}}))
    dump("truth", "\n".join(T))
