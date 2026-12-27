from policyengine_uk.model_api import *


class firm_code_uplift(Variable):
    value_type = float
    entity = Firm
    label = "Increase in tribunal awards for not following the Acas Code"
    documentation = (
        "The increase in tribunal awards against the firm in the year because "
        "it unreasonably failed to follow the Acas Code of Practice (TULRCA "
        "1992 s.207A, up to 25%) or, in Northern Ireland, caused the "
        "statutory dispute procedure not to be completed (Employment (NI) "
        "Order 2003 art 17, 10% to 50%). Formula: firm_code_uplift_award_base "
        "times firm_code_uplift_share, limited to the range for the firm's "
        "region. The awards themselves are not in this variable. Paid to the "
        "employee, a term of firm_penalties_and_awards. In Northern Ireland "
        "the result is at least 10% of the base, including when "
        "firm_code_uplift_share is left at 0. Not modelled: art 17(4), under "
        "which a tribunal may increase an award by less than 10%, or not at "
        "all, in exceptional circumstances. Leave such awards out of "
        "firm_code_uplift_award_base; the result then omits any smaller "
        "increase. The range follows the firm's region, not the tribunal's."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/52/section/207A",
        "https://www.legislation.gov.uk/nisi/2003/2902/article/17",
    )

    def formula(firm, period, parameters):
        gov = parameters(period).gov
        region = firm("firm_region", period)
        in_ni = region == region.possible_values.NORTHERN_IRELAND
        ni = gov.economy_ni.employment_rights.code_uplift
        low = where(in_ni, ni.minimum, 0)
        high = where(in_ni, ni.maximum, gov.dbt.employment_rights.code_uplift.maximum)
        base = max_(firm("firm_code_uplift_award_base", period), 0)
        share = firm("firm_code_uplift_share", period)
        applies = base > 0
        return applies * base * min_(max_(share, low), high)
