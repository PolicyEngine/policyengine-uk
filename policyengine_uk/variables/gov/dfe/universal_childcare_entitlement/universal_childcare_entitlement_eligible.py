from policyengine_uk.model_api import *
from policyengine_uk.utils.childcare import (
    universal_childcare_terms,
    annual_rows,
)


class universal_childcare_entitlement_eligible(Variable):
    value_type = bool
    entity = Person
    label = "eligible for universal childcare entitlement"
    definition_period = YEAR
    documentation = (
        "Legal eligibility, independent of standalone take-up, in at least "
        "one of the year's terms. A child in a reception class gets no "
        "universal hours: its school place meets the entitlement "
        "(early_years_term_share_before_school). Native eligibility starts "
        "with the term after the minimum-age birthday. Supplied legacy "
        "annual shares or working totals retain snapshot-age eligibility."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/2006/21/section/7",
        "https://www.legislation.gov.uk/ukpga/2016/5/section/1",
        "https://www.legislation.gov.uk/uksi/2014/2147/regulation/3",
        "https://www.legislation.gov.uk/uksi/2014/2147/regulation/4",
        "https://www.gov.uk/government/publications/early-education-and-childcare--2/early-education-and-childcare-valid-from-1-april-2026",
    )

    def formula(person, period, parameters):
        country = person.household("country", period)
        countries = country.possible_values
        in_england = country == countries.ENGLAND
        # Childcare (Early Years Provision Free of Charge) Regulations 2016 (part 33)
        # The regulation above requires an "English local authority" to secure early years provision, limiting the entitlement to England.

        age = person("age", period)
        p = parameters(period).gov.dfe.universal_childcare_entitlement
        meets_age_condition = (age >= p.age.min) & (age < p.age.max)
        annual = annual_rows(person, period)
        if not annual.all():
            terms = universal_childcare_terms(person, period, parameters)
            meets_age_condition = where(
                annual,
                meets_age_condition,
                (age < p.age.max) & np.logical_or.reduce(terms),
            )
        not_compulsory_age = ~person("is_of_compulsory_school_age", period)

        # Eligibility for the working parent entitlement does not remove the
        # universal hours: Childcare Act 2016 s.1(6)(a) counts them towards
        # the working parent's 30 hours, which extended_childcare_entitlement
        # then tops up.

        # Section 7 of the Childcare Act 2006
        # The regulation above limits free early years provision to children under compulsory school age.

        # The duty lasts until compulsory school age, but a council meets it
        # for a child in a state-funded or council-funded reception class
        # through the school place: DfE's statutory guidance (April 2026,
        # footnotes 7 and 17, paras A4.8 and C.6) gives such a child no free
        # hours outside it. A child starting reception in September keeps
        # the summer term.
        before_school = person("early_years_term_share_before_school", period)
        return (
            in_england & meets_age_condition & not_compulsory_age & (before_school > 0)
        )
