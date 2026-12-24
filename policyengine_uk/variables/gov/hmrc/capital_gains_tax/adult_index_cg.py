from policyengine_uk.model_api import *
from policyengine_uk.utils.rank_members import rank_members
from policyengine_core.simulations import *


class adult_index_cg(Variable):
    value_type = int
    entity = Person
    label = "rank by capital gains among household members aged 18 or over"
    documentation = (
        "Ranks household members aged 18 or over by capital gains, largest "
        "first, starting at 1; 0 for everyone under 18. Equal gains rank by "
        "age, eldest first, and then put the household head first, then the head of a family. It picks whose "
        "marginal capital gains tax rate is simulated (two branch simulations "
        "per household). A modelling choice, not law: capital gains tax has "
        "no age condition."
    )
    definition_period = YEAR

    def formula(person, period, parameters):
        return (
            rank_members(
                person,
                period,
                ~person("age_under_18", period),
                -person("capital_gains_before_response", period),
                -person("age", period),
                ~person("is_resolved_household_head", period),
                ~person("is_benunit_head", period),
                group="household",
            )
            + 1
        )
