def annual_director_employee_scale(class_1):
    """Return the employee scale for a supported director earnings period."""
    directors = class_1.directors
    for schedule in (
        directors.full_year_category_a_2022_23,
        directors.full_year_category_a_2023_24,
    ):
        if schedule.in_effect:
            return schedule.employee_scale
    return None
