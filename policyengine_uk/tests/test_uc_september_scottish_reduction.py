"""Scottish working-age Council Tax Reduction at the September boundary."""

import numpy as np

from policyengine_uk.tests.test_uc_september_repair import families


def test_scottish_school_leaver_and_pupil():
    sim = families(
        2026,
        [
            (9600, [(16, pupil, cost)], 0, "SCOTLAND")
            for pupil in (False, True)
            for cost in (2400, 0)
        ],
    )
    # SSI 2021/249 regs 6 and 57. Before September the applicable amount
    # is £10,680.80. Without childcare the income is £8,300 + 12 × £351.88.
    # After leaving, the excess is £9,340 - £4,968.60.
    early = 1500 - 0.2 * (8300 + 12 * 351.88 - 10680.80)
    late = 1500 - 0.2 * (9340 - 4968.60)
    # Childcare reduces excess income by 15% of charges. For the pupil
    # the annual £1,000 charges give £19.23 a week under reg 78(3).
    expected = [
        (5 * (early + 0.2 * 0.15 * 2400) + 7 * late) / 12,
        (5 * early + 7 * late) / 12,
        early + 0.2 * (52 * 19.23 - 850),
        early,
    ]
    actual = sim.calculate("council_tax_reduction", 2026)
    np.testing.assert_array_equal(
        np.rint(actual.astype(float) * 100), np.rint(np.array(expected) * 100)
    )
    # The weekly rounding also applies to the leaver. The unrounded
    # reduction is (5 × £1,131.648 + 7 × £625.72) / 12 plus
    # 20% × (52 × £19.23 - 5 × £170).
    np.testing.assert_allclose(
        actual, [866.5153, 836.5233, 1161.6400, 1131.6480], atol=0.001, rtol=0
    )


def test_no_extra_calendar_calculations_without_crossing(monkeypatch):
    from policyengine_uk.utils import uc_september

    sim = families(2025, [(9600, [(10, False, 2400)], 0, "WALES")])
    sim.calculate("uc_pre_september_periods", 2025)
    calls = []
    birthday = uc_september.birth_day

    def counted(person, period):
        calls.append(person.count)
        return birthday(person, period)

    monkeypatch.setattr(uc_september, "birth_day", counted)
    sim.calculate("uc_childcare_element_eligible_children", 2025)
    assert calls == []
