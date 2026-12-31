from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.country import Country


class healthy_start_vouchers_in_income(Variable):
    label = "Healthy Start vouchers counted in income and spending"
    documentation = (
        "The survey records Scottish Best Start Foods in the same field as "
        "Healthy Start vouchers. For families in Scotland from 2019-20 to "
        "2023-24 this is the part of the family's reported amount above the "
        "Best Start Foods the model pays them, so the two add up to the "
        "larger one. Each member keeps the same share of what they reported. "
        "From 2024-25 the model counts Scottish awards only through "
        "Best Start Foods, and this is zero in Scotland."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://doc.ukdataservice.ac.uk/doc/9367/mrdoc/pdf/9367_frs_2023-24_question_instructions_final.pdf#page=109"

    def formula(person, period, parameters):
        return person("healthy_start_vouchers", period)

    def formula_2019(person, period, parameters):
        in_scotland = person.household("country", period) == Country.SCOTLAND
        vouchers = person("healthy_start_vouchers", period)
        family = person.benunit
        best_start_foods = family.sum(family.members("best_start_foods", period))
        reported = family.sum(family.members("healthy_start_vouchers", period))
        share_above = np.divide(
            max_(reported - best_start_foods, 0),
            reported,
            out=np.zeros(len(vouchers)),
            where=reported > 0,
        )
        return where(
            in_scotland & (best_start_foods > 0), vouchers * share_above, vouchers
        )

    def formula_2024(person, period, parameters):
        in_scotland = person.household("country", period) == Country.SCOTLAND
        return where(in_scotland, 0, person("healthy_start_vouchers", period))
