from policyengine_uk.tests.test_joint_charge_roles import *  # noqa


def test_all_false_pupils():
    out = benefit_and_charges(
        (50_000, 18, SCHOOL, NOT_PARTNER), (40_000, 18, SCHOOL, NOT_PARTNER), (0, 0)
    )
    # £27.05 + 2 x £17.90 a week, 52 weeks.
    assert out == (pytest.approx(3268.20, abs=0.01), [0, 0, 0])
