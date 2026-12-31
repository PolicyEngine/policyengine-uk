from policyengine_uk.model_api import *


class lifetime_isa_withdrawals(Variable):
    value_type = float
    entity = Person
    label = "Gross Lifetime ISA withdrawals"
    documentation = (
        "Gross annual removals from a Lifetime ISA, including any amount withheld for the withdrawal charge. "
        "Exclude qualifying transfers to another Lifetime ISA and withdrawals after death. "
        "Also exclude Schedule paragraph 11 amounts: invalid-account payments, excess payments and their proceeds, "
        "proper management fees and charges, defaults or losses outside the investor's control, and bonus recoupments. "
        "In 2017-18 any reported withdrawal cancels the whole bonus and carries no charge, except that "
        "certified terminal illness preserves the bonus. If another Lifetime ISA opened in 2017-18 stands, "
        "leave out the cancelled account's withdrawal, and leave its payments out of lifetime_isa_payments. "
        "This flow does not update the supplied Lifetime ISA balance. Annual age and transaction conditions are assumed to apply to the recorded withdrawals. It applies only to the year it is entered for. Enter it again for any later year it is true of. A year left blank counts as no withdrawal."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = FLOW
    default_value = 0
    reference = "https://www.legislation.gov.uk/uksi/1998/1870/schedule"
