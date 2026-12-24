import numpy as np
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation
from policyengine_uk.model_api import YEAR, Person, Variable
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import person_variable_with_inputs_zeroed as zeroed

Y = 2026
LOG = []


def reform(rate):
    class income_tax_charges(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR

        def formula(person, period, parameters):
            gives = person("marriage_allowance_relinquished", period) > 0
            if not gives.any():
                return np.zeros(person.count)
            net = zeroed(person.simulation, period, ["employment_income"], "net_income")
            route = zeroed(person.simulation, period, ["employment_income"], "uses_property_allowance")
            el = zeroed(person.simulation, period, ["employment_income"], "marriage_allowance_relinquished")
            charge = rate * gives * np.maximum(0, person("property_rental_income", period) - net)
            LOG.append((person.simulation.branch_name[-60:], person("employment_income", period).tolist(), gives.tolist(), net.tolist(), route.tolist(), el.tolist(), charge.tolist()))
            return charge

    class R(Reform):
        def apply(self):
            self.update_variable(income_tax_charges)

    return R


def couple(pays, land, rate, election=None, route=None):
    rent, exp, fc = land
    P = {"l": {"age": {Y: 40}, "employment_income": {Y: pays[0]}, "property_rental_income": {Y: rent}, "property_income": {Y: rent - exp}, "property_finance_costs": {Y: fc}}, "o": {"age": {Y: 38}, "employment_income": {Y: pays[1]}}}
    for n, k in (("makes_marriage_allowance_election", election), ("uses_property_allowance", route)):
        if k is not None:
            for p, v in zip(("l", "o"), k):
                P[p][n] = {Y: v}
    return Simulation(situation=dict(people=P, benunits={"b": {"members": ["l", "o"], "is_married": {Y: True}}}, households={"h": {"members": ["l", "o"], "region": {Y: "LONDON"}}}), reform=reform(rate))


def test_debug():
    out = []
    for pays, land, rate in (((12000, 14000), (800, 0, 50), .15), ((11000, 13000), (1000, 0, 400), .18), ((11000, 30000), (1000, 0, 400), .18), ((11000, 30000), (900, 0, 0), .18), ((11000, 13000), (2000, 300, 100), .18)):
        for e in (None, (False, False), (True, False), (False, True)):
            LOG.clear()
            s = couple(pays, land, rate, e)
            t = s.calculate("income_tax", Y).tolist()
            out.append(f"{pays} {land} {rate} election {e}: tax {t} total {sum(t):.2f} uses {s.calculate('uses_property_allowance', Y).tolist()} elects {s.calculate('makes_marriage_allowance_election', Y).tolist()}")
            if e is None and land[0] <= 1000:
                out += ["   " + str(x) for x in LOG[-6:]]
            else:
                out.append("   " + str(LOG[-1:]))
    raise AssertionError("SUMMARY\n" + "\n".join(out))
