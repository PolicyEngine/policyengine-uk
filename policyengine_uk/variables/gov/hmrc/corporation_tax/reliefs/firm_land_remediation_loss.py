from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_loss_sources import (
    unrelieved_property_loss,
    unrelieved_trading_loss,
)


class firm_land_remediation_loss(Variable):
    value_type = float
    entity = Firm
    label = "Firm qualifying land remediation loss"
    documentation = (
        "Loss on which a company claims the land remediation tax credit (CTA "
        "2009 s.1152), for its trade and its UK property business "
        "separately: in each, the lower of the unrelieved loss of that "
        "business and 150% of the qualifying land remediation expenditure "
        "deducted in it. Another deficit, such as a non-trading loan "
        "relationship deficit, is not such a loss. Each loss is after the "
        "additional deduction and after relief against the same period's "
        "other profits, which s.1153(1)(a) counts whether or not claimed. "
        "Where both businesses make a loss, the property loss takes those "
        "profits first, because its relief is automatic (CTA 2010 s.62(3)); "
        "this order is a modelling choice. The trading loss is then reduced, "
        "as s.1153(1)(b) and (c) require, by the loss carried back "
        "(firm_trading_loss_carried_back) and the loss surrendered as group "
        "relief (firm_trading_loss_surrendered), and, as a modelling choice "
        "so that one loss is not surrendered twice, by the loss surrendered "
        "for an SME R&D payable credit (firm_rd_surrenderable_loss). Losses "
        "brought forward are ignored (s.1153(2)). The model takes the whole "
        "loss as surrendered for the credit; the loss carried forward falls "
        "by the same amount (s.1158), which the input "
        "firm_losses_brought_forward of the next year must reflect. Not "
        "modelled: a UK property business loss surrendered as group relief "
        "(CTA 2010 s.99(1)(e)) and a claim for part of the credit."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1152",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1153",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1158",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/62",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.reliefs.land_remediation
        carried_back_or_surrendered = (
            firm("firm_trading_loss_carried_back", period)
            + max_(firm("firm_trading_loss_surrendered", period), 0)
            + firm("firm_rd_surrenderable_loss", period)
        )
        trading_loss = max_(
            unrelieved_trading_loss(firm, period, parameters)
            - carried_back_or_surrendered,
            0,
        )
        property_loss = unrelieved_property_loss(firm, period, parameters)
        trade_spend = max_(firm("firm_land_remediation_expenditure", period), 0)
        property_spend = max_(
            firm("firm_land_remediation_expenditure_property_business", period), 0
        )
        return min_(trading_loss, p.loss_cap_rate * trade_spend) + min_(
            property_loss, p.loss_cap_rate * property_spend
        )
