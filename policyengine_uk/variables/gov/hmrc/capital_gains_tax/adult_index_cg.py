from policyengine_uk.model_api import *
from policyengine_uk.utils.rank_members import rank_members
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.household.demographic.is_resolved_household_head import (
    stated_household_head,
)
from policyengine_core.simulations import *


class adult_index_cg(Variable):
    value_type = int
    entity = Person
    label = "rank by capital gains among household members aged 18 or over"
    documentation = (
        "Ranks household members aged 18 or over by capital gains, largest "
        "first, starting at 1; 0 for everyone under 18. Equal gains rank by "
        "age, eldest first, and then put a stated household head first, then "
        "the stated head of a family, then the head that the model takes "
        "where nobody states one. It picks whose "
        "marginal capital gains tax rate is simulated (two branch simulations "
        "per household). A modelling choice, not law: capital gains tax has "
        "no age condition."
    )
    definition_period = YEAR

    def formula(person, period, parameters):
        family_head = person("is_benunit_head", period)
        family_heads_stated = is_supplied_input(
            person, "is_benunit_head", period, family_head
        )
        return (
            rank_members(
                person,
                period,
                ~person("age_under_18", period),
                -person("capital_gains_before_response", period),
                -person("age", period),
                ~stated_household_head(person, period),
                # The model's own household head is the first listed of the
                # eldest, so a stated family head comes before them.
                ~(family_head & family_heads_stated),
                ~person("is_resolved_household_head", period),
                ~family_head,
                group="household",
            )
            + 1
        )
