from policyengine_uk.tests.test_child_maintenance_service_rates import (
    PREFIX,
    _income_route,
    _simulation,
)


def test_a_month_reads_the_weekly_amount():
    s = _simulation(_income_route(156))
    got = {
        n: s.calculate(f"{PREFIX}{n}", "2026-03").tolist()
        for n in (
            "weekly_rate",
            "weekly_rate_after_shared_care",
            "weekly_rate_available",
            "weekly_rate_after_shared_care_available",
            "assessed_route",
            "shared_care_nights",
        )
    }
    assert got == "print"
