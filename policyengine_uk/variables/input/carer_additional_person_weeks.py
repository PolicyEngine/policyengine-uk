from policyengine_uk.model_api import *


class carer_additional_person_weeks(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    default_value = -1
    label = "Award weeks for Carer Additional Person Payment"
    documentation = (
        "Enter 0 to 52 award weeks for which the additional people qualify "
        "and Carer Support Payment is payable. Supply the amount actually "
        "paid as carer_support_payment, including for moves outside Scotland. "
        "An entry for qualifying care applies to the whole year unless you "
        "specify weeks. Use 52 weeks for annual amounts. At -1 we estimate "
        "payable weeks from a shorter underlying award or the payment. "
        "We assume steady overlap only for State Pension and a war widow's "
        "pension, or when at least half the weekly rate remains. We count the "
        "weeks a war widow's pension leaves something in from "
        "war_widows_pension_weeks. Otherwise we use the unreduced "
        "rate, as we do if nothing remains or the payment exceeds 52 "
        "reduced weeks by more than £1, or if a shorter award and its payment "
        "don't fit steady overlap. Annual totals do "
        "not show which weeks were payable. Enter weeks when an overlapping "
        "benefit leaves few payable weeks, you move within the UK, the "
        "underlying award lasts part of the year, earnings fall, care starts "
        "late or has ended (enter 0 if no weeks qualify), or for bereavement. "
        "An earlier year's value carries forward, unless anyone in the "
        "household has weeks entered for the later year: then we estimate "
        "the weeks of everyone in it without an entry. Other households' "
        "entries don't matter. Enter the weeks again each year. "
        "This input does not "
        "change Scottish Carer Supplement or Carer Support Payment."
    )
    reference = [
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/14B",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/42",
    ]
