"""Support firms receive, and the public service income memo.

``firm_support_received`` is two parts: Exchequer and levy-funded support. It
is reported beside the firm's tax, never netted off it, and it is not a term
of ``gov_spending``. ``firm_public_service_income`` is a memo of sales to the
state and is not added to any total. These tests check those boundaries on the
variable graph, and that each pound sits in exactly one place.
"""

import pytest

from policyengine_uk import CountryTaxBenefitSystem
from policyengine_uk.variables.gov.gov_spending import GOV_SPENDING_VARIABLES

SUPPORT_TOTALS = (
    "firm_support_received",
    "firm_exchequer_support_received",
    "firm_levy_funded_support_received",
)
MEMO = "firm_public_service_income"
TAX_TOTALS = ("firm_tax", "firm_only_tax", "firm_borne_tax")


@pytest.fixture(scope="module")
def system():
    return CountryTaxBenefitSystem()


def _adds(system, name):
    adds = system.variables[name].adds or []
    return [a for a in adds if isinstance(a, str)]


def _reachable(system, name, seen=None):
    """Every variable a total sums, following nested adds lists."""
    seen = set() if seen is None else seen
    for term in _adds(system, name):
        if term not in seen:
            seen.add(term)
            _reachable(system, term, seen)
    return seen


def test_support_is_the_sum_of_its_two_parts(system):
    assert sorted(_adds(system, "firm_support_received")) == [
        "firm_exchequer_support_received",
        "firm_levy_funded_support_received",
    ]


def test_support_and_memo_are_not_government_spending(system):
    for name in (*SUPPORT_TOTALS, MEMO):
        assert name not in GOV_SPENDING_VARIABLES
    reachable = set(GOV_SPENDING_VARIABLES)
    for name in GOV_SPENDING_VARIABLES:
        if name in system.variables:
            reachable |= _reachable(system, name)
    for name in (*SUPPORT_TOTALS, MEMO):
        assert name not in reachable
        assert not (_reachable(system, name) & reachable)


def test_support_and_memo_are_not_netted_off_tax(system):
    support = {*SUPPORT_TOTALS, MEMO}
    support |= _reachable(system, "firm_support_received")
    support |= _reachable(system, MEMO)
    for total in TAX_TOTALS:
        assert not (_reachable(system, total) | {total}) & support, total
        subtracts = system.variables[total].subtracts or []
        assert not set(subtracts) & support, total


def test_each_term_sits_in_exactly_one_place(system):
    exchequer = set(_adds(system, "firm_exchequer_support_received"))
    levy = set(_adds(system, "firm_levy_funded_support_received"))
    memo = set(_adds(system, MEMO))
    assert not exchequer & levy
    assert not exchequer & memo
    assert not levy & memo


def test_every_term_is_a_firm_amount_in_pounds(system):
    for total in (
        "firm_exchequer_support_received",
        "firm_levy_funded_support_received",
        MEMO,
    ):
        for term in _adds(system, total):
            variable = system.variables[term]
            assert variable.entity.key == "firm", term
            assert variable.definition_period == "year", term
            assert variable.unit == "currency-GBP", term
            assert variable.documentation, term


RECEIVING_MEMOS = (
    "firm_late_payment_interest_received",
    "firm_late_payment_fixed_sums_received",
    "firm_judgment_interest_received",
    "firm_basic_loss_payment_received",
    "firm_occupiers_loss_payments_received",
    "firm_business_tenancy_compensation_received",
    "firm_ni_business_tenancy_compensation_received",
    "firm_farm_disturbance_compensation_received",
    "firm_fixed_recoverable_costs_received",
    "firm_attachment_of_earnings_admin_income",
    "firm_gift_aid_repayment_received",
    "firm_public_lending_right_received",
    "firm_riot_compensation_received",
    "firm_ct_instalment_interest_received",
)


@pytest.mark.parametrize("memo", RECEIVING_MEMOS)
def test_receiving_memos_are_in_no_total(system, memo):
    """Sums a firm receives from another firm are memos: the payer's side is
    counted, so adding the receiver's side would count the pound twice. So
    are receipts from the state that are neither support nor a service sold:
    a tax repayment, a royalty set by law and compensation for a loss."""
    assert memo in system.variables
    totals = (
        *SUPPORT_TOTALS,
        MEMO,
        *TAX_TOTALS,
        "firm_penalties_and_awards",
        "firm_statutory_fees",
        *GOV_SPENDING_VARIABLES,
    )
    for total in totals:
        if total in system.variables:
            assert memo not in _reachable(system, total) | {total}, total
