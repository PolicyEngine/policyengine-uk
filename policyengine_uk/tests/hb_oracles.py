"""Independent Housing Benefit expectations for synthetic households."""

import numpy as np


def payable_hb(annual):
    """49.5p is the first weekly amount rounding up to 50p (regs 75, 80)."""
    return np.where(annual >= 0.495 * 52, annual, 0)


def hb_share(annual, share):
    """Split one statutory deduction, rounding half up (reg 74(5))."""
    pence = np.rint(np.asarray(annual, dtype=float) * 100 / 52)
    # Compare in thousandths of a penny to ignore float32 share noise.
    mills = np.rint(pence * np.asarray(share, dtype=float) * 1000)
    return np.where(share == 1, annual, (mills + 500) // 1000 * 52 / 100)


def shared_hb_deductions(sim, amounts, shares):
    """Sum each family's rounded shares of the household's person amounts."""
    people = sim.populations["household"].members_entity_id
    families = sim.populations["benunit"].members_entity_id
    homes = np.empty(len(shares), dtype=int)
    homes[families] = people
    return np.array(
        [
            hb_share(amounts[people == home], share).sum()
            for home, share in zip(homes, shares)
        ]
    )
