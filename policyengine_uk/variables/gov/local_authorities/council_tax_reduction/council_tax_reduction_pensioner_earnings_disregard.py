from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income._earnings_disregard_conditions import (
    meets_additional_earnings_disregard_hours,
    pensioner_esa_earnings_disregard_qualifies,
)
from policyengine_uk.variables.household.demographic.country import Country


class council_tax_reduction_pensioner_earnings_disregard(Variable):
    value_type = float
    entity = BenUnit
    label = "Council Tax Reduction pensioner earnings disregard"
    documentation = (
        "Sums disregarded from the net earnings of a pension-age applicant and "
        "partner under the national Council Tax Reduction rules for "
        "pensioners in England, Wales and Scotland. A lone parent has £25 a "
        "week, a person who qualifies through the national ESA route £20, an "
        "applicant with a partner £10 and anyone else £5, capped at net earnings. The additional earnings disregard of £17.10 (£37.10 "
        "in Scotland from 6 April 2020 to 4 April 2021) is added where a work "
        "condition is met and net earnings at least equal the other "
        "disregards and the additional amount. The amounts and work "
        "conditions come from the national pensioner schedules. An employee's actual earnings have the same "
        "kinds of deduction (SI 2012/2885 Sch 1 para 19, WSI 2013/3029 Sch 1 "
        "para 13, SSI 2012/319 reg 33), so the model applies the Housing Benefit "
        "net earnings rules with the scheme's own share "
        "of pension contributions (council_tax_reduction_net_earnings). The "
        "notional tax on estimated earnings "
        "and on self-employed profit can differ (Scotland deducts only the "
        "personal allowance, SSI 2012/319 regs 33(4) and 37(1)); the model "
        "applies the Housing Benefit approximation to all of them. The earnings test leaves out "
        "childcare charges, which the model does not deduct from Council Tax "
        "Reduction income. The £20 "
        "disregards for other disability routes, carers and some part-time "
        "occupations, and the exempt work disregard, are not modelled. Zero "
        "for families that are not the schemes' pensioners "
        "(council_tax_reduction_pensioner), whose schemes are local in "
        "England and have their own schedules in Wales and Scotland, and "
        "outside Great Britain."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/4",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/19",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/3",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/13",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/2",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/33",
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/3",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.local_authorities
        england = p.england.council_tax_reduction.pensioners.earnings_disregard
        wales = p.wales.council_tax_reduction.pensioners.earnings_disregard
        scotland = p.scotland.council_tax_reduction.pensioners.earnings_disregard
        country = benunit.household("country", period)
        in_england = country == Country.ENGLAND
        in_wales = country == Country.WALES
        in_scotland = country == Country.SCOTLAND

        def national(amount):
            return select(
                [in_wales, in_scotland],
                [wales[amount], scotland[amount]],
                default=england[amount],
            )

        # The applicant's and partner's earnings. A household head who applies
        # alone (council_tax_reduction_head_applies_alone) is a single person
        # with no partner or children.
        net_earnings = benunit("council_tax_reduction_net_earnings", period)
        head_applies_alone = benunit("council_tax_reduction_head_applies_alone", period)
        # SI 2012/2885 Sch 4 paras 2 and 8; WSI 2013/3029 Sch 3 paras 2 and 8;
        # SSI 2012/319 Sch 2 paras 2 and 8. A lone parent has £25 in all,
        # not £25 plus para 8's £5, as for Housing Benefit.
        person = benunit.members
        eligible_members = person(
            "is_council_tax_reduction_applicant_or_partner", period
        )
        # Scotland's paragraph 5(1)(d)(ii) refers to the 2008 regulations.
        esa = pensioner_esa_earnings_disregard_qualifies(
            person, period, benunit.project(~in_scotland)
        )
        weekly_amount = select(
            [
                ~head_applies_alone & benunit("is_lone_parent", period),
                benunit.any(eligible_members & esa),
                ~head_applies_alone & benunit("is_couple", period),
            ],
            [national("lone_parent"), national("esa"), national("couple")],
            default=national("single"),
        )
        standard = min_(weekly_amount * WEEKS_IN_YEAR, net_earnings)
        # Para 10 in each: the additional earnings disregard.
        additional_amount = national("additional") * WEEKS_IN_YEAR
        # "Equal or exceed", compared in pence: net earnings are float32.
        covers_additional = np.round(net_earnings.astype(float), 2) >= np.round(
            (standard + additional_amount).astype(float), 2
        )
        hours_rules = parameters(
            period
        ).gov.dwp.housing_benefit.means_test.income_disregard
        has_child = benunit.any(
            person("is_child_or_young_person_for_legacy_benefits", period)
        )
        # Wales requires the pensioner family premium in the couple route.
        has_child = where(
            in_wales,
            benunit("council_tax_reduction_pensioner_family_premium", period) > 0,
            has_child,
        )
        family_with_child = ~head_applies_alone & (
            (benunit("is_couple", period) & has_child)
            | benunit("is_lone_parent", period)
        )
        meets_conditions = meets_additional_earnings_disregard_hours(
            benunit,
            period,
            hours_rules,
            eligible_members,
            person("is_disabled_for_benefits", period) | esa,
            family_with_child,
        )
        additional = where(
            meets_conditions & covers_additional,
            additional_amount,
            0,
        )
        # The pensioner schedules apply to the schemes' pensioners: the
        # qualifying age for State Pension Credit, and no income-related
        # benefit or Universal Credit award (SI 2012/2885 reg 3; WSI
        # 2013/3029 reg 3; SSI 2012/319 reg 12).
        pensioner = benunit("council_tax_reduction_pensioner", period)
        in_great_britain = in_england | in_wales | in_scotland
        return where(pensioner & in_great_britain, standard + additional, 0)
