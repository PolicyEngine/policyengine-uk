from policyengine_uk.model_api import *


class firm_ofs_fte_students(Variable):
    value_type = float
    entity = Firm
    label = "Full-time equivalent higher education students of the provider"
    documentation = (
        "The provider's full-time equivalent higher education students in "
        "the latest OfS data at 1 July, which picks the band of the Office "
        "for Students registration fee. An input, not a charge: the tier "
        "measure of gov.fees.office_for_students.registration_fee. Defaults "
        "to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "person"
    reference = "https://www.officeforstudents.org.uk/for-providers/registering-with-the-ofs/ofs-registration-fees/fee-bands/"
