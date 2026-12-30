from policyengine_uk.model_api import *
from policyengine_uk.utils.employer_ni import (
    _DirectorBands,
    by_secondary_rate,
    secondary_class_1_bands,
)


class salary_sacrifice_pension_ni_employer(Variable):
    label = "Employer NI on salary sacrifice pension contributions above cap"
    documentation = (
        "Additional employer Class 1 National Insurance due because salary "
        "sacrifice pension contributions above the cap enter NIC-only "
        "earnings. It is the employer's complete Class 1 liability "
        "(ni_class_1_employer) on the employee's earnings, less the liability "
        "on the same earnings without the NIC-only excess "
        "(salary_sacrifice_pension_ni_excess). The excess is the "
        "top slice of earnings: it bears the secondary percentage only above "
        "the secondary threshold, or above the upper secondary threshold for "
        "an earner under 21 (SSCBA 1992 s.9A) or the apprentice upper "
        "secondary threshold for an apprentice under 25 (s.9B), subject to any higher "
        "veteran or special tax site threshold, and nothing "
        "for an earner under 16. The earner's age is tested on each payday, as "
        "in ni_class_1_employer, except that a veteran or special tax site claim "
        "takes the age of the year. "
        "\n\n"
        "This measures part of ni_class_1_employer, which already charges the "
        "NIC-only excess. Do not add it to a National Insurance total."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://policyengine.org/uk/research/uk-salary-sacrifice-cap",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/9",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/9A",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/9B",
    )

    def formula(person, period, parameters):
        gov = parameters(period).gov
        class_1 = gov.hmrc.national_insurance.class_1
        excess = person("salary_sacrifice_pension_ni_excess", period)
        # The earnings ni_class_1_employer charges, which include the excess.
        earnings = person("ni_class_1_income", period)
        employer_ni = gov.contrib.policyengine.employer_ni
        if not employer_ni.exempt_employer_pension_contributions:
            earnings = earnings + person("employer_pension_contributions", period)
        bands = secondary_class_1_bands(person, period, class_1)
        # Subtract taxable earnings before applying the rate, preserving the
        # full-year calculation even when earnings dwarf the excess.
        charged = sum(
            share
            * (max_(earnings - threshold, 0) - max_(earnings - excess - threshold, 0))
            for share, threshold in bands
        )
        if isinstance(bands, _DirectorBands):
            charged = where(
                bands.changes,
                bands.charged(earnings) - bands.charged(earnings - excess),
                charged,
            ).astype(charged.dtype)
        return by_secondary_rate(person, period, lambda rate: rate * charged, class_1)
