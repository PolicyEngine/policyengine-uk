from policyengine_uk.model_api import *


class uc_childcare_element_eligible_children(Variable):
    value_type = int
    entity = BenUnit
    label = "Universal Credit childcare element eligible children"
    documentation = (
        "Number of children or qualifying young people for whom the claimant "
        "is responsible and pays relevant childcare charges. Attribute "
        "childcare_expenses to each child the charges cover to identify "
        "them. With only family-level costs the model estimates the count "
        "from child elements. Supply uc_childcare_element_eligible_children "
        "when the charges cannot be attributed and the estimate is wrong."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/33/made",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/36/made",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        responsible_child = person("uc_child_index", period) != -1
        charges_by_child = (
            person("childcare_expenses", period) > 0
        ) & responsible_child
        children_with_charges = benunit.sum(charges_by_child)
        children_with_element = benunit.sum(
            person("uc_individual_child_element", period) > 0
        )
        return where(
            children_with_charges > 0, children_with_charges, children_with_element
        )
