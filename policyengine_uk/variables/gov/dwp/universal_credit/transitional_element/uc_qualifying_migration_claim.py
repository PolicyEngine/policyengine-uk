from policyengine_uk.model_api import *


class uc_qualifying_migration_claim(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    label = "Qualifying Universal Credit migration claim for a transitional element"
    documentation = (
        "Supply a boolean or the number 0 or 1. Omit the flag for a "
        "benefit unit or omit the whole column to use false. A supplied "
        "column needs a valid value in every row. Missing values, text "
        "and other numbers raise an error. "
        "Set true only for the calendar year the first assessment starts, "
        "after checking that the sole claimant or both joint claimants had "
        "valid migration notices and claimed by the final deadline, "
        "including any extension. Apply regulation 50's exclusions for "
        "changes of benefit unit and its rule for an ineligible partner. "
        "Exclude cases where protection has ceased or the claim continues "
        "an earlier award. A legacy benefit closing, a voluntary claim or "
        "a capital disregard alone cannot establish this fact. A claim for "
        "another year cannot qualify this assessment. Leave the amounts "
        "out of this flag: the model checks separately that the total "
        "legacy amount exceeds indicative Universal Credit, as regulation "
        "52(1) of SI 2014/1230 requires."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/44",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/45",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/46",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/48",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/50",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/52",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/56",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/57",
    )

    def formula(benunit, period, parameters):
        # A qualifying claim in another year cannot establish this claim.
        return False
