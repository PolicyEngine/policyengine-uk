from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import explicitly_false_rows


def only_exempt_occupants(household, period, parameters):
    """Scotland's rule (SI 1997/728 Sch 1 paras 10, 18 and 23): everyone is
    under 18, severely mentally impaired, or a student or similar."""
    people = household.members
    exemptions = parameters(period).gov.local_authorities.council_tax.exemptions
    category = people("council_tax_liability_disregard_category", period)
    exempt = (
        (people("age", period) < exemptions.young_occupant_age_limit)
        | (category == category.possible_values.SEVERELY_MENTALLY_IMPAIRED)
        | people("is_relevant_person_for_council_tax_exemption", period)
    )
    return ~household.any(~exempt)


class is_council_tax_exempt_dwelling(Variable):
    value_type = bool
    entity = Household
    label = "Home is exempt from council tax because of who lives there"
    documentation = (
        "Whether no council tax is due because of who lives in the home.\n"
        "- England and Wales (SI 1992/558 article 3; in Wales from 1 April "
        "2026, regulation 29 of WSI 2026/8): every resident aged 18 or over "
        "is a student or similar (Class N, or Class X for Welsh care "
        "leavers); everyone is under 18 (Class S); or everyone is severely "
        "mentally impaired, alone or with students or similar (Class U). "
        "Class U says 'occupied only', so a child under 18 who is neither "
        "ends it. In England and in Wales before April 2026, an impaired-only "
        "home loses Class U if council_tax_reduction_liable_person is entered "
        "as false for every adult. Otherwise we assume resident liability.\n"
        "- Scotland (SI 1997/728 Schedule 1 paragraphs 10, 18 and 23): "
        "everyone is in one of those groups, in any mix.\n\n"
        "Ages come from age, a verified severe mental impairment from "
        "council_tax_liability_disregard_category, and students and similar "
        "people from is_relevant_person_for_council_tax_exemption. "
        "Northern Ireland has no council tax, so this is false there.\n\n"
        "Not modelled: classes that turn on something else, such as armed "
        "forces accommodation, annexes for dependent relatives, halls of "
        "residence, visiting forces, diplomats and homes for Ukrainian "
        "guests; a Welsh care leaver who lives with both a severely mentally "
        "impaired person and a child; Welsh medical impairment without the "
        "disregard category; an absent owner who is a student or severely "
        "mentally impaired, which keeps Class U; the start of Classes S and U "
        "on 1 April 1995, so earlier years are exempt too, unless every adult "
        "is entered as not liable."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/1992/558/article/3",
        "https://www.legislation.gov.uk/wsi/2026/8/regulation/29/made",
        "https://www.legislation.gov.uk/uksi/1997/728/schedule/1",
    )

    def formula(household, period, parameters):
        people = household.members
        council_tax = parameters(period).gov.local_authorities.council_tax
        age = people("age", period)
        under_18 = age < council_tax.exemptions.young_occupant_age_limit
        resident = age >= council_tax.discounts.resident_minimum_age
        category = people("council_tax_liability_disregard_category", period)
        impaired = category == category.possible_values.SEVERELY_MENTALLY_IMPAIRED
        relevant = people("is_relevant_person_for_council_tax_exemption", period)

        occupied = household.nb_persons() > 0
        all_under_18 = ~household.any(~under_18)
        # Class N: every resident, who is 18 or over (LGFA 1992 s.6(5)), or
        # every occupant.
        residents_all_relevant = household.any(resident) & ~household.any(
            resident & ~relevant
        )
        all_relevant = ~household.any(~relevant)
        # Class U looks at every occupant.
        all_impaired_or_relevant = household.any(impaired) & ~household.any(
            ~impaired & ~relevant
        )
        country = household("country", period).decode_to_str()
        # Class U(1)(a) alone tests liability. Paragraph (b) covers mixed
        # homes independently, as does Welsh regulation 29 from April 2026.
        requires_liability = (country == "ENGLAND") | (
            (country == "WALES") & council_tax.exemptions.wales_requires_liability
        )
        not_liable = explicitly_false_rows(
            people, "council_tax_reduction_liable_person", period
        )
        class_u = all_impaired_or_relevant & (
            ~requires_liability
            | household.any(relevant)
            | ~household.any(resident)
            | household.any(resident & ~not_liable)
        )
        england_and_wales = (
            all_under_18 | residents_all_relevant | all_relevant | class_u
        )
        scotland = only_exempt_occupants(household, period, parameters)

        return occupied & select(
            [np.isin(country, ["ENGLAND", "WALES"]), country == "SCOTLAND"],
            [england_and_wales, scotland],
            default=False,
        )
