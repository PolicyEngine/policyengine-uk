"""The income-based JSA parameters are described as income-based (#39).

Contributory (contribution-based) Jobseeker's Allowance is a separate benefit,
with its own parameters in gov.dwp.JSA.contrib. Its rates and disregards are in
other regulations, so a description that names the wrong one misleads.
"""

import pytest

from policyengine_uk.system import system

INCOME_BASED = system.parameters.gov.dwp.JSA.income


def test_no_income_based_jsa_parameter_is_called_contributory():
    called_contributory = [
        parameter.name
        for parameter in INCOME_BASED.get_descendants()
        if "contributory" in (parameter.description or "").lower()
    ]
    assert not called_contributory


@pytest.mark.parametrize(
    "name", ["couple", "income_disregard_couple", "income_disregard_lone_parent"]
)
def test_corrected_descriptions_say_income_based(name):
    description = getattr(INCOME_BASED, name).description
    assert "income-based Jobseeker's Allowance" in description
