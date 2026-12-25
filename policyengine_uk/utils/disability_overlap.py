"""Resolve calculated annual awards for the same person.

Unless AFIP was already adjusted, SI 1979/597 reg 6 and Sch 1 row 5A
deduct it from PIP or DLA once. With no award dates, apply a smaller
annual payment to care/daily living first, then mobility. Direct amount
inputs bypass the component formulas as usual.
"""

from policyengine_uk.model_api import max_, where
from policyengine_uk.utils.benefit_unit import HALF_PENNY
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory
from policyengine_uk.variables.household.demographic.country import Country


def afip(person, period):
    return max_(person("armed_forces_independence_payment", period), 0)


def after_afip(person, period, annual, care=0, *, pip=False):
    deduction = max_(afip(person, period) - care, 0)
    # Regulation 17 prevents a second adjustment in the opposite direction.
    deduction = where(person("afip_already_adjusted", period), 0, deduction)
    if pip:
        deduction = where(can_claim_pip(person, period), deduction, 0)
    elif period.start.year >= 2025:
        # Scottish Adult DLA uses legacy categories. Transfers finished in
        # December 2025. Preserve main’s unadjusted amount in the mixed year.
        adult_scot = (person.household("country", period) == Country.SCOTLAND) & (
            person("age", period) >= 18
        )
        if period.start.year == 2025:
            deduction = where(adult_scot, 0, deduction)
        else:
            # SSI 2025/3 reg 5(b) excludes entitlement, even for partial AFIP.
            annual = where(adult_scot & (afip(person, period) > 0), 0, annual)
    balance = annual - deduction
    return where((deduction > 0) & (balance < HALF_PENNY), 0, balance)


def can_claim_pip(person, period):
    # SI 2013/387 reg 5. SR 2016/227 commenced on 20 June 2016,
    # so 2016 is the first annual period with NI transfers.
    eligible = person("age", period) >= 16
    if period.start.year < 2016:
        eligible = eligible & (
            person.household("country", period) != Country.NORTHERN_IRELAND
        )
    return eligible


def replaced_by_pip(person, period):
    # SI 2013/387 reg 17 and SR 2016/227 reg 17. Treat the transfer
    # as completed, including where PIP has moved to Scottish ADP.
    pip = person("pip", period) > 0
    # Deduction of AFIP cannot revive an earlier DLA award.
    offset = (afip(person, period) > 0) & (
        (person("pip_dl_category", period) != PIPCategory.NONE)
        | (person("pip_m_category", period) != PIPCategory.NONE)
    )
    replacement = pip | offset | (person("adult_disability_payment", period) > 0)
    return replacement & can_claim_pip(person, period)


def pays_adp(person, period):
    # SSI 2022/54 reg 4(a). Keep the routing flag so PIP cannot restart.
    return person("uses_adp", period) & (afip(person, period) == 0)


def pays_cdp(person, period):
    # SSI 2021/174 reg 10(b)-(d).
    return (
        person("uses_cdp", period)
        & (afip(person, period) == 0)
        & ~replaced_by_pip(person, period)
    )
