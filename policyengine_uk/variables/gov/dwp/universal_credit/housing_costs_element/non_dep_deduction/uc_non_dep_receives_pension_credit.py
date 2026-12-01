from policyengine_uk.model_api import *


class uc_non_dep_receives_pension_credit(Variable):
    value_type = bool
    entity = BenUnit
    label = (
        "Pension Credit receipt proxy for the Universal Credit non-dependant exemption"
    )
    documentation = (
        "Whether a benefit unit has positive Pension Credit in a simulation "
        "branch and has no liability for the household’s rent "
        "(benunit_is_liable_for_household_rent). A family that pays the "
        "householder as a boarder or lodger can meet this test. The branch sets "
        "every unit’s Universal Credit housing costs element to zero to break "
        "the calculation cycle. It carries over the other inputs and Pension "
        "Credit reforms from the main simulation. If a renter’s Universal "
        "Credit award with the carer element depends on housing costs, the "
        "branch can change whether that award is positive. That can affect "
        "the Pension Credit severe disability addition and the amount used "
        "for the exemption. The non-dependant exemption uses this result for "
        "claimants and partners."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/16",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/8",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/15",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/I/paragraph/1",
        "https://www.legislation.gov.uk/nisr/2016/236/regulation/31/made",
    )

    def formula(benunit, period, parameters):
        # Set every family's housing costs element to zero in the branch to
        # break the cycle through Universal Credit and the pension-age route.
        simulation = benunit.simulation
        # Income tax is independent of the UC housing element. Calculate
        # the earnings counterfactuals on the parent so this branch and
        # ordinary Pension Credit share them whichever is requested first.
        benunit.members("pension_credit_income_tax_without_earnings", period)
        benunit.members(
            "legacy_means_test_uncounted_income_tax_without_earnings", period
        )
        name = "uc_non_dep_pension_credit"
        while name in simulation.branches or name == simulation.branch_name:
            name += "_"
        branch = simulation.get_branch(name)
        try:
            branch.set_input(
                "uc_housing_costs_element", period, np.zeros(benunit.count)
            )
            pension_credit = branch.calculate("pension_credit", period)
        finally:
            # A later period or changed input must start from current inputs.
            del simulation.branches[name]
        # A boarder's or lodger's family can still have a claimant or partner
        # who pays nothing and can be a non-dependant, so only liability for
        # the household's rent rules the family out here.
        return (pension_credit > 0) & ~benunit(
            "benunit_is_liable_for_household_rent", period
        )
