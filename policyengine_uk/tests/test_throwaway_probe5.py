"""Throwaway: a reform that adds a variable, and the donor's neutralized one."""

import numpy as np
from policyengine_core.periods import YEAR
from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable

from policyengine_uk.entities import Person
from policyengine_uk.tests.test_adopted_populations_export import GDP_PER_HEAD, pensioner


def test_print():
    class made_up_amount(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "Made-up amount"

        def formula(person, period):
            return 2 * person("employment_income", period)

    class Add(Reform):
        def apply(self):
            self.add_variable(made_up_amount)

    class Off(Reform):
        def apply(self):
            self.neutralize_variable("income_tax")

    r = pensioner(1, GDP_PER_HEAD, reform=Add)
    r.build_from_populations(pensioner(2, GDP_PER_HEAD, employment_income=30_000.0).populations)
    try:
        first = r.calculate("made_up_amount", 2023)
    except Exception as error:
        first = f"{type(error).__name__}: {error}"[:200]
    s = pensioner(1, GDP_PER_HEAD)
    s.build_from_populations(pensioner(2, GDP_PER_HEAD, employment_income=30_000.0, reform=Off).populations)
    raise AssertionError(f"added: {first}; donor neutralized: {np.asarray(s.calculate('income_tax', 2023))}, baseline {np.asarray(s.baseline.calculate('income_tax', 2023))}")
