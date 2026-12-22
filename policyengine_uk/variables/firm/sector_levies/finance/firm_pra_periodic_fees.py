from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_pra_periodic_fees(Variable):
    value_type = float
    entity = Firm
    label = "PRA periodic fees"
    documentation = (
        "Periodic fees a PRA-authorised person pays the Prudential "
        "Regulation Authority for the fee year (1 March to the end of "
        "February; model year Y is the fee year starting 1 March Y), under "
        "the PRA Rulebook Fees Part rule 3.3: the minimum periodic fee "
        "(Table IA), the A1 deposit acceptors tariff on modified eligible "
        "liabilities by tranche, the A3 and A4 insurers tariffs on gross "
        "written premium and best estimate liabilities (Table IIIA), and "
        "the Future Banking Data fee (Table IIA): the factor times total periodic fees excluding the minimum, for deposit acceptors other than credit unions. The A3 and A4 "
        "premium and liability components are added; rule 3.4's weightings "
        "(90/10 and 60/40) are taken as already reflected in the Table IIIA "
        "rates, an interpretation the model could not confirm. Bases are "
        "used as exact amounts: the 'part £ million' rounding is not "
        "modelled. Rates read for 2026/27; earlier years give 0 and later years carry the 2026/27 rates forward (carried forward, not a forecast). Not "
        "modelled, supply them in firm_pra_periodic_fees_other_blocks: the "
        "A5, A6 and A10 blocks (with the Future Banking Data fee on A10 fees for firms dealing as principal), the model maintenance fee, the Gibraltar "
        "and non-directive modifications, and the nil minimum fee of small "
        "credit unions and friendly societies."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_is_pra_authorised"
    reference = (
        "https://www.prarulebook.co.uk/pra-rules/fees",
        "https://www.prarulebook.co.uk/pra-rules/fees/periodic-fees-schedule-fee-rates-and-modifications-for-the-period-from-1-march-2023-to-29-february-2/13-07-2026?p=1",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.pra.periodic_fees
        million = 1e6

        def base(variable):
            return max_(firm(variable, period), 0) / million

        a1 = p.a1.calc(base("firm_fees_modified_eligible_liabilities"))
        insurers = (
            p.a3_premiums.calc(base("firm_fees_general_insurance_premiums"))
            + p.a3_liabilities.calc(base("firm_fees_general_insurance_liabilities"))
            + p.a4_premiums.calc(base("firm_fees_life_insurance_premiums"))
            + p.a4_liabilities.calc(base("firm_fees_life_insurance_liabilities"))
        )
        # Table IIA: total periodic fees excluding the minimum, for deposit
        # acceptors (A1) other than credit unions. A10 firms dealing as
        # principal enter their A10 fees and this fee on them as other blocks.
        pays_future_banking_data = (a1 > 0) & ~firm("firm_is_credit_union", period)
        future_banking_data = where(
            pays_future_banking_data, (a1 + insurers) * p.future_banking_data_rate, 0
        )
        computed = p.minimum_fee + a1 + insurers + future_banking_data
        other = max_(firm("firm_pra_periodic_fees_other_blocks", period), 0)
        return where(p.in_force, computed, 0) + other
