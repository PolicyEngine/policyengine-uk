from policyengine_uk.model_api import *


class oxford_council_tax_reduction_assessment_date(Variable):
    value_type = int
    entity = BenUnit
    label = "Oxford Council Tax Reduction assessment date"
    documentation = (
        "A date in the relevant assessment week, written as YYYYMMDD. "
        "It determines whether regular Bereavement Support Payment instalments "
        "enter the Universal Credit route's weekly income. The default is "
        "6 October of the assessment year."
    )
    definition_period = YEAR
    unit = "date"
    reference = (
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/4",
    )

    def formula(benunit, period, parameters):
        return period.start.year * 10000 + 1006
