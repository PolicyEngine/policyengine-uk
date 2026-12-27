"""The variables of the fee table (``parameters/gov/fees``).

The rows are parameters; ``policyengine_uk.fee_table`` reads them from the
files and makes each row's input, its result, a memo by body, and the totals
the rows name. Core registers a class from this file only if its
``__module__`` is this module, so the builder is given ``__name__``. See
docs/book/usage/firm-fee-table.md.
"""

from pathlib import Path

from policyengine_uk.entities import Firm
from policyengine_uk.fee_table import build_fee_variables
from policyengine_uk.variables.household.demographic.geography import Region

TABLE_DIR = Path(__file__).parents[3] / "parameters" / "gov" / "fees"

ENGLAND = (
    "NORTH_EAST",
    "NORTH_WEST",
    "YORKSHIRE",
    "EAST_MIDLANDS",
    "WEST_MIDLANDS",
    "EAST_OF_ENGLAND",
    "LONDON",
    "SOUTH_EAST",
    "SOUTH_WEST",
)
# The regions each value of a row's ``nations`` covers. UK rows apply
# everywhere, including a firm whose region is UNKNOWN; so do GB rows, which
# leave out only Northern Ireland. A row for one nation applies only where
# the firm's region is in that nation.
NATIONS = {
    "UK": None,
    "GB": tuple(r.name for r in Region if r.name != "NORTHERN_IRELAND"),
    "ENGLAND": ENGLAND,
    "WALES": ("WALES",),
    "SCOTLAND": ("SCOTLAND",),
    "NORTHERN_IRELAND": ("NORTHERN_IRELAND",),
}

_OUTSIDE = (
    " It is not a tax: it is kept out of firm_tax, firm_only_tax, "
    "firm_borne_tax, firm_tax_change_total, firm_tax_incidence and gov_tax, "
    "and out of firm_statutory_cost. Each row of the fee table is in exactly "
    "one of firm_statutory_levies, firm_statutory_fees and "
    "firm_penalties_and_awards. Supplied profits are already net of these "
    "amounts, so there is no corporation tax feedback."
)

TOTALS = {
    "firm_statutory_levies": dict(
        label="Firm statutory levies",
        documentation=(
            "Levies the law requires the firm to pay to a body that is not "
            "HM Revenue and Customs, such as industry training levies, from "
            "the rows of the fee table whose total is firm_statutory_levies "
            "and the variables those rows name." + _OUTSIDE
        ),
    ),
    "firm_statutory_fees": dict(
        label="Firm statutory fees",
        documentation=(
            "Fees the law sets for things the firm must do or chooses to do, "
            "such as filing at Companies House and the data protection fee, "
            "from the rows of the fee table whose total is "
            "firm_statutory_fees." + _OUTSIDE
        ),
    ),
    "firm_penalties_and_awards": dict(
        label="Firm penalties and awards",
        documentation=(
            "Fixed penalties and statutory awards the firm pays when it "
            "breaks a rule, from the rows of the fee table whose total is "
            "firm_penalties_and_awards and the variables those rows name. "
            "They arise from a breach, not from complying." + _OUTSIDE
        ),
    ),
}

globals().update(
    build_fee_variables(
        table_dir=TABLE_DIR,
        entity=Firm,
        prefix="firm",
        region_variable="firm_region",
        nation_map=NATIONS,
        totals=TOTALS,
        module_name=__name__,
        currency="currency-GBP",
    )
)
