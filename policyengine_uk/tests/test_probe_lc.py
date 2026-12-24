from policyengine_uk import Simulation


def test_probe():
    out = []
    for la in ("MERTON", "NEWHAM", "KINGSTON_UPON_THAMES"):
        for pay in (0, 3000, 6000, 8000, 12000):
            for prot in (False, True):
                m = ["w", "p", "c"]
                s = Simulation(
                    situation=dict(
                        people=dict(
                            w=dict(
                                age=40,
                                employment_income=pay,
                                weekly_hours=16 if pay else 0,
                            ),
                            p=dict(age=41),
                            c=dict(age=12),
                        ),
                        benunits=dict(
                            b=dict(
                                members=m,
                                would_claim_uc=True,
                                would_claim_council_tax_reduction=True,
                                council_tax_reduction_family_premium_protected=prot,
                            )
                        ),
                        households=dict(
                            h=dict(
                                members=m,
                                region="LONDON",
                                local_authority=la,
                                council_tax=1500,
                            )
                        ),
                    )
                )
                f = lambda v: round(float(s.calculate(v, 2026)[0]), 2)
                out.append(
                    (la[:3], pay, prot)
                    + tuple(
                        f(v)
                        for v in (
                            "council_tax_reduction_applicable_amount",
                            "council_tax_reduction",
                            "universal_credit",
                            "uc_maximum_amount",
                            "council_tax_reduction_applicable_income",
                            "council_tax_reduction_working_age_earnings_disregard",
                        )
                    )
                )
    raise AssertionError("\n" + "\n".join(map(str, out)))
