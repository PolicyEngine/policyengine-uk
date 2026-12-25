"""Throwaway: the invariant of the changed search, on more homes."""
import random

from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._hospital_stay import _match_carers


def test_everybody_else_stays_matched():
    wanted = {i: None for i in range(5)}
    paid = {0: 3, 1: 2, 2: 2, 3: 2, 4: 2}
    listed = [False, True, True, True, True]
    bad = []
    rng = random.Random(0)
    ids = list(range(5))
    a, b = _match_carers(wanted, paid, listed, ids), _match_carers(wanted, paid, listed, ids, couple=(0, 1))
    for _ in range(200_000):
        k = rng.choice([5, 6]); ids = list(range(k))
        w = {i: rng.choice([None] * 6 + [1, 2, 3]) for i in ids if rng.random() < 0.92}
        p = {i: rng.choice([1, 2, 3]) for i in ids if rng.random() < 0.9}
        l = [p.get(i) != 3 for i in ids]
        x, z = _match_carers(w, p, l, ids), _match_carers(w, p, l, ids, couple=(0, 1))
        if x.keys() != z.keys():
            bad.append((w, p, l, x, z))
    assert not bad, (len(bad), min(bad, key=lambda q: len(q[2])))
