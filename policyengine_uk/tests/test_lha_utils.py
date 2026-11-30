import pandas as pd

from policyengine_uk.utils import lha


def test_empty_published_table_has_no_rate_cells():
    table = pd.DataFrame(
        columns=[
            "year",
            "brma",
            "lha_category",
            "rate",
            "percentile_30",
            "uc_rate",
            "uc_percentile_30",
        ]
    )
    rates = lha.PublishedRates(table)
    assert rates.at("rate", 2025).shape == (0, 5)
    values, years = rates.latest("rate", 2025)
    assert values.shape == years.shape == (0, 5)
    assert years.dtype.kind == "i"
