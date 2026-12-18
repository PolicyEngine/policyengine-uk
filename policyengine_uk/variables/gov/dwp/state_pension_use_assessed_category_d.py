from policyengine_uk.model_api import *


class state_pension_use_assessed_category_d(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Use an assessed Category D State Pension award"
    default_value = False
    documentation = (
        "Select complete assessed pension components instead of reported receipts "
        "for a stable 52-week ordinary Great Britain none/Category A/Category B "
        "case from 2026-27, using projected rates in later years. Monetary "
        "defaults then mean assessed zeros. Category C, "
        "GMP-linked or deferral increments, international residence provisions, "
        "other overlapping personal benefits and partial-year cases are outside "
        "this route. Leave this off for unknown facts and survey records. A direct "
        "state_pension input retains the engine's input precedence."
    )
