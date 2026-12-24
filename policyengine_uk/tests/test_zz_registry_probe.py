def test_print_registry():
    from policyengine_uk.data import economic_assumptions as e
    from policyengine_uk.system import system

    m = e._uprating_index_map()
    u = e._unmapped_uprating_indices(m)
    listed = {v: k for k, vs in m.items() for v in vs}
    names = [
        "pension_contributions_via_salary_sacrifice",
        "water_and_sewerage_charges",
        "housing_service_charges",
        "rail_usage",
    ]
    raise AssertionError(
        repr(
            (
                u,
                {n: (listed.get(n), system.variables[n].uprating) for n in names},
                sorted(e.COUNTRY_UPRATED_INPUTS),
                [
                    n
                    for n, v in system.variables.items()
                    if v.uprating and n not in listed
                ],
            )
        )
    )
