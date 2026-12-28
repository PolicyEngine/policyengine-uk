from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import exact_total
from policyengine_uk.utils.single_precision import exact_difference


class taxable_rent_a_room_income(Variable):
    value_type = float
    entity = Person
    label = "taxable rent-a-room income"
    documentation = (
        "Rent-a-room receipts above the individual's limit, brought into "
        "account as profits of a UK property business. They are not "
        "relievable receipts for the property allowance. "
        "If you override this amount for anyone, enter it for everyone for that year. "
        "Omitted entries count as zero."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/ukpga/2005/5/section/797",
        "https://www.legislation.gov.uk/ukpga/2005/5/section/783BB",
    ]

    def formula(person, period, parameters):
        # To the penny, so that it adds up to exactly a limit where it should.
        return exact_difference(
            exact_total(person, period, "rent_a_room_receipts"),
            person("rent_a_room_relief", period),
        )
