from policyengine_uk.model_api import *


class housing_benefit_savings_credit_only_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit income for a savings-credit-only Pension Credit award"
    documentation = (
        "Annual income for Housing Benefit when the claimant or partner "
        "receives Savings Credit alone. The model starts with the Pension "
        "Credit income assessment, removes assessed war pension income and "
        "adds the Savings Credit payable. It deducts the same childcare "
        "amount as the general Housing Benefit calculation, limited by "
        "age-based charge caps and the remaining earnings and eligible tax "
        "credits. It also subtracts the higher part of the lone-parent or "
        "permitted-work disregard above the Pension Credit disregard, the "
        "additional Housing Benefit earnings disregard and the applicable "
        "spousal maintenance disregard. The model floors the result at zero. "
        "The Pension Credit assessment already includes deemed income from "
        "capital. The statutory adjustments can also include a partner "
        "outside the Pension Credit assessment or income that the "
        "authority treats as the claimant's."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/27",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/5/paragraph/20",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/25",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/VI",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/30",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/31",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/28",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/29",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/6/paragraph/21",
    )

    def formula(benunit, period, parameters):
        # SI 2006/214 reg 27(1) and (3) (NI: SR 2006/406 reg 25): the
        # Secretary of State's assessment of net income for the award, less
        # the war pension income it counts: the model takes the authority to
        # disregard war pensions in full under a section 134(8) local scheme,
        # as the general route does (HB/CTB Guidance Manual P2.576 lets it
        # modify the Pension Service's figure for that).
        pension_credit_income = max_(
            0,
            benunit("pension_credit_income", period)
            - benunit("pension_credit_war_pension_income", period),
        )
        # Reg 27(4)(a): the savings credit payable. A savings-credit-only
        # award pays only the savings credit, so this is the Pension Credit
        # paid (under the Pension Credit freeze, the frozen amount).
        savings_credit_payable = benunit("pension_credit", period)
        # Regulation 27(4)(b) uses the childcare charges under
        # regulation 30(1)(c). Read the shared model deduction, which caps
        # charges at remaining earnings and eligible tax credits.
        childcare = benunit(
            "housing_benefit_applicable_income_childcare_element", period
        )
        # Reg 27(4)(c)(i) and (d) (NI: reg 25(4)(c)(i) and (d)): the
        # Secretary of State's figure is after the SPC Regs 2002 Sch VI
        # earnings disregards (pension_credit_earnings_disregard), so only the
        # higher amounts Housing Benefit allows come off: the excess of
        # the lone-parent (Sch 4 para 2) or permitted-work (para 5A) amount
        # over the existing Pension Credit deduction, plus the separate
        # additional disregard (para 9). Read the shared applied standard
        # before isolating para 9, so replaced or pre-existing disregards
        # are not deducted again. Other special-standard grounds do not
        # independently modify the Pension Credit assessment. This route
        # has no specified-accommodation disregard.
        lone_parent = benunit("is_lone_parent", period)
        permitted = max_(benunit("housing_benefit_permitted_work_disregard", period), 0)
        standard = benunit(
            "housing_benefit_applied_standard_earnings_disregard", period
        )
        additional = max_(
            0, benunit("housing_benefit_applicable_income_disregard", period) - standard
        )
        higher_standard = where(
            lone_parent | (permitted > 0),
            max_(0, standard - benunit("pension_credit_earnings_disregard", period)),
            0,
        )
        # Reg 27(4)(c)(ii): Pension Credit counts spousal maintenance in full
        # (SPC Regs 2002 reg 15(5)(d)), so the higher amount Housing Benefit
        # disregards is all of its Sch 5 para 20 disregard.
        maintenance = benunit("housing_benefit_maintenance_disregard", period)
        disregard = higher_standard + additional + maintenance
        return max_(
            0,
            pension_credit_income + savings_credit_payable - childcare - disregard,
        )
