# Firm tax incidence

How a change in firm-only tax liability (`firm_tax_change_total`) is shared between households in `firm_tax_incidence`. The capital, consumer and labour shares must each lie between 0 and 1 and sum to 1; `firm_tax_incidence` raises an error otherwise. The default puts all of it on capital, as `corporate_incident_tax_revenue_change` does today.

`capital_foreign_share` is the part of capital's share that falls on owners outside the UK, which reaches no UK household. It defaults to 0. With a foreign share, the households' weighted incidence is (1 - capital x capital_foreign_share) times the total; the total itself is unchanged.
