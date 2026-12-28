from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.expenditure_credit import (
    expenditure_credit_after_notional_tax,
)


class firm_rdec_excess_payable(Variable):
    value_type = float
    entity = Firm
    label = "Firm R&D expenditure credit in excess of corporation tax"
    documentation = (
        "R&D expenditure credit treated as paid to the company for the year. "
        "Step 1 sets the credit against the year's corporation tax. Step 2 "
        "removes the notional tax deduction: what is left may not exceed the "
        "credit less corporation tax on the credit. Under the merged scheme "
        "(section 1042K) the rate is the main rate where the company has "
        "profits chargeable at the main rate ignoring the credit and the "
        "small profits rate otherwise; before April 2024 (section 104N) it is "
        "always the main rate. A company in the "
        "marginal relief band counts as charged at the main rate, as does a "
        "company barred from the small profits rate "
        "(firm_small_profits_rate_excluded) with profits ignoring the credit; "
        "with none, it gets the small profits rate (section 1042K(5)(b)). For a "
        "ring fence trade (firm_rd_in_ring_fence_trade) the rate is the main "
        "or small ring fence profits rate, 30% or 19%, plus the "
        "supplementary charge (section 1042K(6)-(8)); before April 2024 it "
        "is always the main one (section 104N(3)). From April 2024 the main "
        "one applies where supplied ring fence profits are chargeable at it "
        "ignoring the credit. Where no ring fence figures are supplied, step "
        "1 sets the credit against tax at the ordinary rates, and the main "
        "ring fence rate applies where the firm also has a trading profit "
        "after capital allowances, as an approximation. Step 1 does not "
        "count the supplementary charge: HMRC's CT600L guidance settles it "
        "at step 6, though section 332(1) of the Corporation Tax Act 2010 "
        "can be read the other way. The result is before step 6, so part of "
        "it may settle other liabilities rather than be paid in cash. "
        "Profits ignoring the credit are taxable total profits less the credit, "
        "with no recalculation of the carried-forward loss restriction. The "
        "notional tax deduction is not paid: it is set against later "
        "corporation tax or surrendered (section 1042L), which is not "
        "modelled. Step 3 caps what is left by reference to PAYE and NIC: "
        "under the merged scheme at £20,000 plus three times the company's "
        "relevant PAYE and NIC liabilities (section 1112B, input "
        "firm_relevant_paye_nic_liabilities); before April 2024 at the "
        "company's PAYE and NIC on R&D staff (section 104P, input "
        "firm_rd_staff_paye_nic). The cap applies only when "
        "firm_rdec_paye_nic_cap_supplied is true; with the flag true and the "
        "input left at 0, the payable amount is nil before April 2024 and "
        "£20,000 under the merged scheme. The excess over the cap is not paid but "
        "added to the next period's credit (section 1042J, before April 2024 "
        "section 104N step 3), which is not modelled. Not modelled either: "
        "the reduction of the cap by any Chapter 2 credit (section 1112B(4)), "
        "the proportionate reduction of the £20,000 for a period under 12 "
        "months, the section 1112E exemption for companies creating or "
        "managing intellectual property (leave the input unset), set-off "
        "against other periods and liabilities and group surrender."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/4/section/104N/2024-03-31",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1042I",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1042K",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1042L",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1112B",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/104P/2024-03-31",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax
        # Step 1: the tax after community investment and double taxation
        # relief, which reduce the tax chargeable before the credits.
        tax = firm("corporation_tax_before_credits", period) - (
            firm("firm_community_investment_tax_relief", period)
            + firm("firm_double_taxation_relief", period)
        )
        credit = firm("firm_rd_expenditure_credit", period)
        # Step 2 (s.1042K, before April 2024 s.104N): the notional tax
        # deduction is the excess of the step 1 amount over the credit less
        # notional tax on the credit. s.104N uses the main rate throughout.
        merged = p.rd_relief.merged_scheme_in_effect
        ring_fence = p.ring_fence
        if not merged:
            rate = p.main_rate
            ring_fence_rate = ring_fence.main_rate
        else:
            in_ring_fence = firm("firm_rd_relief_in_ring_fence", period)
            # The credit is a receipt of the ring fence or of another trade.
            taxable_ex_credit = max_(
                firm("firm_taxable_profit_outside_ring_fence", period)
                - where(in_ring_fence, 0, credit),
                0,
            )
            ring_fence_ex_credit = where(
                in_ring_fence,
                max_(
                    firm("firm_ring_fence_profits_after_reliefs", period)
                    - max_(firm("firm_ring_fence_losses_brought_forward", period), 0),
                    0,
                ),
                firm("firm_ring_fence_chargeable_profits", period),
            )
            # Added up, not taken off the total: single precision could leave a
            # company at the lower limit just above it.
            augmented_ex_credit = (
                taxable_ex_credit
                + ring_fence_ex_credit
                + firm("firm_exempt_distributions", period)
            )
            lower = firm("firm_corporation_tax_lower_limit", period)
            # A company barred from the small profits rate has all its
            # profits chargeable at the main rate.
            excluded = firm("firm_small_profits_rate_excluded", period)
            main_rate_profits = (taxable_ex_credit > 0) & (
                (augmented_ex_credit > lower) | excluded
            )
            rate = (
                where(main_rate_profits, p.main_rate, p.small_profits_rate)
                if p.small_profits_rate_applies
                else p.main_rate
            )
            ring_fence_lower = ring_fence.marginal_relief.lower_limit / (
                1 + firm("firm_n_associated_companies", period)
            )
            main_rate_ring_fence_profits = (ring_fence_ex_credit > 0) & (
                (augmented_ex_credit > ring_fence_lower) | excluded
            )
            # With no ring fence figures, trading profits stand in for them.
            trading_profit = firm("firm_taxable_trading_profit", period) - firm(
                "firm_capital_allowances", period
            )
            ring_fence_rate = where(
                where(
                    in_ring_fence,
                    main_rate_ring_fence_profits,
                    main_rate_profits & (trading_profit > 0),
                ),
                ring_fence.main_rate,
                ring_fence.small_profits_rate,
            )
        rate = where(
            firm("firm_rd_in_ring_fence_trade", period),
            ring_fence_rate + ring_fence.supplementary_charge.rate,
            rate,
        )
        # Step 1: set the credit against the year's corporation tax; step 2
        # as above.
        after_step_2 = expenditure_credit_after_notional_tax(credit, tax, rate)
        # Step 3 (s.1042I with s.1112B; before April 2024 s.104N with
        # s.104P): cap by reference to PAYE and NIC liabilities.
        if merged:
            cap_p = p.rd_relief.paye_nic_cap
            cap = cap_p.amount + cap_p.multiplier * firm(
                "firm_relevant_paye_nic_liabilities", period
            )
        else:
            cap = firm("firm_rd_staff_paye_nic", period)
        supplied = firm("firm_rdec_paye_nic_cap_supplied", period)
        return where(supplied, min_(after_step_2, cap), after_step_2)
