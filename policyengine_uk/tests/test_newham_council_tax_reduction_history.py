from policyengine_uk import CountryTaxBenefitSystem


def test_newham_general_means_test_dates_and_fallback():
    parameters = CountryTaxBenefitSystem().parameters
    for date, expected in (
        ("2021-04-01", (0.25, 6_000)),
        ("2022-04-01", (0.20, 16_000)),
        ("2023-04-01", (0.20, 16_000)),
        ("2024-04-01", (0.20, 16_000)),
        ("2025-04-01", (0.25, 6_000)),
        ("2026-04-01", (0.25, 6_000)),
    ):
        means_test = parameters(
            date
        ).gov.local_authorities.newham.council_tax_reduction.means_test
        assert (means_test.withdrawal_rate, means_test.capital_limit) == expected, date
