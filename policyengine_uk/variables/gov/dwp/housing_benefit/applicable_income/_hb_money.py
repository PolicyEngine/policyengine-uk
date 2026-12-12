"""Preserve the precision of Housing Benefit assessment operands."""

from typing import NamedTuple

import numpy as np


PENCE_PER_POUND = 100
BASIS_POINTS_PER_UNIT = 10_000
MAX_SCALED_OPERAND = 2**53 // (4 * BASIS_POINTS_PER_UNIT)


def scaled_encoding(amount, scale):
    """Find a unique grid value that encodes to the original precision."""
    stored = np.asarray(amount)
    if stored.dtype.kind != "f":
        stored = stored.astype(np.float64)
    in_range = np.abs(stored) <= MAX_SCALED_OPERAND / scale
    scaled = np.rint(np.where(in_range, stored, 0).astype(np.float64) * scale)

    def encodes(candidate):
        return (candidate / scale).astype(stored.dtype) == stored

    ambiguous = encodes(scaled - 1) | encodes(scaled + 1)
    exact = in_range & encodes(scaled) & ~ambiguous
    return np.where(exact, scaled, np.nan), ambiguous


class HBMoney(NamedTuple):
    """Vector amounts in pounds and, where recoverable, exact whole pence.

    Keep the original calculation for rows with ambiguous storage. A missing
    penny encoding otherwise keeps the binary64 pounds calculation. Only
    source operands are decoded, so arithmetic cannot restore a penny
    encoding after losing a fractional component.
    """

    native: np.ndarray
    pounds: np.ndarray
    pence: np.ndarray
    ambiguous: np.ndarray

    @classmethod
    def from_amount(cls, amount):
        pence, ambiguous = scaled_encoding(amount, PENCE_PER_POUND)
        return cls.calculated(amount, amount, pence, ambiguous)

    @classmethod
    def calculated(cls, native, pounds, pence, ambiguous):
        pounds = np.where(np.isnan(pence), pounds, pence / PENCE_PER_POUND)
        return cls(native, pounds, pence, ambiguous)

    def __add__(self, other):
        return self.calculated(
            self.native + other.native,
            self.pounds + other.pounds,
            self.pence + other.pence,
            self.ambiguous | other.ambiguous,
        )

    def __sub__(self, other):
        return self.calculated(
            self.native - other.native,
            self.pounds - other.pounds,
            self.pence - other.pence,
            self.ambiguous | other.ambiguous,
        )

    def where(self, condition, other):
        return HBMoney(*(np.where(condition, a, b) for a, b in zip(self, other)))

    def minimum(self, other):
        chosen = self.where(
            (self.pounds <= other.pounds) | np.isnan(self.pounds), other
        )
        return chosen._replace(native=np.minimum(self.native, other.native))

    def nonnegative(self):
        chosen = self.from_amount(0).where(self.pounds < 0, self)
        return chosen._replace(native=np.maximum(0, self.native))

    def times_weeks(self, weeks):
        return self.calculated(
            self.native * weeks,
            self.pounds * weeks,
            self.pence * weeks,
            self.ambiguous,
        )

    def times_rate(self, rate):
        rate_units, _ = scaled_encoding(rate, BASIS_POINTS_PER_UNIT)
        numerator = self.pence * rate_units
        pence = numerator / BASIS_POINTS_PER_UNIT
        exact = (np.abs(numerator) <= 2**53) & (pence == np.trunc(pence))
        zero = (np.asarray(rate) == 0) | (self.pounds == 0)
        pence = np.where(zero, 0, np.where(exact, pence, np.nan))
        return self.calculated(
            self.native * rate, self.pounds * rate, pence, self.ambiguous & ~zero
        )

    def sum_members(self, benunit, members):
        return self.calculated(
            benunit.sum(self.native * members),
            benunit.sum(np.where(members, self.pounds, 0)),
            benunit.sum(np.where(members, self.pence, 0)),
            benunit.any(members & self.ambiguous),
        )
