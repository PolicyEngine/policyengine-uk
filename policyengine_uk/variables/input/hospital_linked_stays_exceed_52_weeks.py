from policyengine_uk.model_api import *


class hospital_linked_stays_exceed_52_weeks(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    default_value = False
    label = "Linked hospital stays exceed 52 weeks"
    documentation = (
        "The model applies one answer to the whole year: with true it makes no "
        "deduction for this person, with false one for every week. Enter true "
        "only if the deductions due for the weeks that aren't exempt come to "
        "less than half of what the model takes for the year with false. If "
        "the deduction is the same every week, that means more than half of the "
        "benefit weeks are exempt. If the person also works for part of the "
        "year, work out both amounts. If the benefits differ, enter true only "
        "if this holds for each of them. "
        "For each non-dependant separately, count only inpatient "
        "days across gaps of 28 days or less. A longer gap restarts the count. "
        "For a couple, count only the weeks when both partners are exempt. "
        "Oxford's working-age scheme requires substantial stays on both sides "
        "of each gap (footnote 16). For Housing Benefit count from the next "
        "benefit week after inpatient day 365 until the next benefit week after "
        "returning home. For pension-age Housing Benefit and English and "
        "Scottish pensioner Council Tax Reduction, allow for the 26 weeks before "
        "a deduction resumes after a return home. Those weeks don't apply to "
        "Pension Credit or to Welsh Council Tax Reduction. "
        "Keep the returning adult listed. This "
        "entry removes their deduction from Housing Benefit, Pension Credit "
        "housing costs and applicable Council Tax Reduction. It does not change "
        "residence, bedrooms or Universal Credit. For one unbroken stay over "
        "52 weeks use is_hospital_patient_for_over_52_weeks."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/II/paragraph/14",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/79",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/59",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/46",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/67/made",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/72",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/53",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/48",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/90",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/3",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/5",
    )
