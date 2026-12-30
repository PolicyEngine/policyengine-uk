from policyengine_uk.model_api import *


class council_tax_reduction_family_premium_protected(Variable):
    value_type = bool
    entity = BenUnit
    label = "Council Tax Reduction claim keeps the family premium its council has ended"
    documentation = (
        "Whether the family's working-age Council Tax Reduction claim keeps "
        "the family premium that the council no longer gives to new claims. "
        "In Merton and Kingston upon Thames, set this for a family that was entitled to a reduction on "
        "30 April 2016 with a child or young person, has had one ever since "
        "and has made no new claim. In Newham, set it for a family that had "
        "the premium immediately before 6 April 2017, or that was claiming "
        "then and had a first child between 6 April 2017 and 31 March 2018. "
        "It has no effect without a child or young person now, at pension "
        "age, or in any other council's scheme. With Universal Credit it "
        "does not change the reduction, because the schemes then take the "
        "Universal Credit maximum amount as the applicable amount, though "
        "council_tax_reduction_applicable_amount still shows the premium. "
        "In 2016-17 every family with a child gets the premium in Merton "
        "and Kingston, whether or not this is set. The exceptional "
        "long-standing lone-parent premium is not modelled. An "
        "input: the model has no claim history."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.merton.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%20L%20B%20Merton%202026-27.pdf",
        "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026",
        "https://www.kingston.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%202026%20-%202027.pdf",
    )
