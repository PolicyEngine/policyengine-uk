from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fca_payment_services_and_e_money_fees(Variable):
    value_type = float
    entity = Firm
    label = "FCA periodic fees for payment services and electronic money"
    documentation = (
        "Periodic fees a fee-paying payment service provider or electronic "
        "money issuer pays the FCA for the fee year (1 April to 31 March; "
        "model year Y is the fee year starting 1 April Y), under FEES 4 "
        "Annex 11R. G.3: the £628 minimum fee plus £0.309 per £1,000 of "
        "relevant income above £100,000. G.4: a £652 flat fee. G.10: the "
        "£2,063 minimum fee plus £43.40 per £1 million of average "
        "outstanding electronic money above £5 million. G.11: a £1,432 flat "
        "fee. A firm that is both a fee-paying payment service provider and "
        "a fee-paying electronic money issuer pays the fees of both blocks "
        "(Part 1B). An electronic money issuer whose only payment services "
        "relate to issuing its own electronic money, or a credit union, "
        "municipal bank or the National Savings Bank, is not a fee-paying "
        "payment service provider (Glossary) and pays G.10 or G.11 only. "
        "The fee-paying electronic money issuer definition also covers the "
        "Bank of England, government departments and local authorities. "
        "The model has no type for them, so their G.10 fee is not modelled. "
        "Bases are used as exact amounts: the 'or part' rounding is not "
        "modelled. Rates read for 2026/27; earlier years give 0 and later "
        "years carry the 2026/27 rates forward (carried forward, not a "
        "forecast). Not modelled: G.2 and G.5, G.15 covered bonds, the "
        "late-data uplift of 10% and the £250 administrative fee."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://handbook.fca.org.uk/handbook/fees4/fees4s15",
        "https://handbook.fca.org.uk/glossary",
        "https://api-handbook.fca.org.uk/files/instrument/FEES/FCA%202026/34-2026-07-02.pdf",
    )

    def formula(firm, period, parameters):
        fca = parameters(period).gov.fca.periodic_fees
        p = fca.payment_services
        kind = firm("firm_fca_payment_institution_type", period)
        types = kind.possible_values
        in_g3 = (kind == types.AUTHORISED_PAYMENT_INSTITUTION) | (
            kind == types.LARGE_ELECTRONIC_MONEY_ISSUER
        )
        in_g4 = (kind == types.SMALL_PAYMENT_INSTITUTION) | (
            kind == types.SMALL_ELECTRONIC_MONEY_INSTITUTION
        )
        # An e-money issuer is in G.3 or G.4 only if it is a fee-paying
        # payment service provider (Glossary); the _ISSUANCE_ONLY types are not.
        in_g10 = (kind == types.LARGE_ELECTRONIC_MONEY_ISSUER) | (
            kind == types.LARGE_ELECTRONIC_MONEY_ISSUER_ISSUANCE_ONLY
        )
        in_g11 = (kind == types.SMALL_ELECTRONIC_MONEY_INSTITUTION) | (
            kind == types.SMALL_ELECTRONIC_MONEY_INSTITUTION_ISSUANCE_ONLY
        )
        income = max_(firm("firm_fca_payment_services_relevant_income", period), 0)
        e_money = max_(firm("firm_fca_average_outstanding_electronic_money", period), 0)
        g3 = p.g3_minimum_fee + p.g3.calc(income / 1e3)
        g10 = p.g10_minimum_fee + p.g10.calc(e_money / 1e6)
        fee = (
            where(in_g3, g3, 0)
            + where(in_g4, p.g4_fee, 0)
            + where(in_g10, g10, 0)
            + where(in_g11, p.g11_fee, 0)
        )
        return where(fca.in_force, fee, 0)
