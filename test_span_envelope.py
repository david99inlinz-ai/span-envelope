import unittest
from decimal import Decimal
from fractions import Fraction

from span_envelope import compare


class SpanEnvelopeTests(unittest.TestCase):
    def assert_statuses(self, result, overall, forward, reverse):
        self.assertEqual(result["status"], overall)
        self.assertEqual(result["forward"]["status"], forward)
        self.assertEqual(result["reverse"]["status"], reverse)

    def test_zero_tolerance_with_different_subdivisions(self):
        corners = [(0, 0, 0), (2, 0, 0), (2, 2, 0)]
        split = [(0, 0, 0), (1, 0, 0), (2, 0, 0), (2, 1, 0), (2, 2, 0)]
        for other in (split, list(reversed(split))):
            with self.subTest(other=other):
                self.assert_statuses(compare(corners, other, 0), "within", "within", "within")

    def test_narrow_off_center_spike_and_swapped_inputs(self):
        flat = [(0, 0, 0), (1, 0, 0)]
        spike = [
            (0, 0, 0), (Decimal(".03"), 0, 0), (Decimal(".05"), 1, 0),
            (Decimal(".06"), 0, 0), (1, 0, 0),
        ]
        tolerance = Fraction(1, 10)
        self.assert_statuses(compare(spike, flat, tolerance), "outside", "outside", "within")
        self.assert_statuses(compare(flat, spike, tolerance), "outside", "within", "outside")

    def test_an_interior_point_can_fail_when_both_endpoints_match(self):
        chord = [(0, 0, 0), (2, 0, 0)]
        arch = [(0, 0, 0), (1, 1, 0), (2, 0, 0)]
        self.assert_statuses(compare(chord, arch, Fraction(1, 2)), "outside", "outside", "outside")

    def test_exact_tangency_counts_as_within(self):
        point = [(1, 1, 0)]
        line = [(0, 0, 0), (2, 0, 0)]
        self.assert_statuses(compare(point, line, 1), "outside", "within", "outside")
        upper = [(0, 0, 1), (2, 0, 1)]
        self.assert_statuses(compare(line, upper, 1), "within", "within", "within")
        self.assert_statuses(compare(line, upper, Fraction(999, 1000)), "outside", "outside", "outside")

    def test_singletons_repeated_vertices_and_three_dimensions(self):
        origin = [(0, 0, 0)] * 3
        distant = [(3, 4, 12)]
        self.assert_statuses(compare(origin, distant, 13), "within", "within", "within")
        self.assert_statuses(compare(origin, distant, 12), "outside", "outside", "outside")
        line = [(0, 0, 0), (0, 0, 2)]
        repeated = [line[0], line[0], line[1], line[1]]
        self.assert_statuses(compare(line, repeated, 0), "within", "within", "within")

    def test_mixed_finite_numeric_types(self):
        first = [(1, 0.5, Decimal("0.125"))]
        second = [(Decimal("1"), Fraction(1, 2), Fraction(1, 8))]
        for tolerance in (0, 0.0, Decimal("0"), Fraction(0)):
            with self.subTest(tolerance=repr(tolerance)):
                self.assert_statuses(compare(first, second, tolerance), "within", "within", "within")

    def test_one_check_does_not_certify_an_unchecked_perturbation(self):
        corners = [(i, i % 2, 0) for i in range(19)]
        split = []
        for left, right in zip(corners, corners[1:]):
            split.extend([left, tuple(Fraction(a + b, 2) for a, b in zip(left, right))])
        split.append(corners[-1])
        equal = compare(corners, split, 0, max_checks=1)
        self.assertIn(equal["status"], {"within", "unresolved"})
        if equal["status"] == "within":
            self.assert_statuses(equal, "within", "within", "within")

        changed = split.copy()
        x, y, _ = changed[15]
        changed[15] = (x, y, 1)
        unequal = compare(corners, changed, 0, max_checks=1)
        self.assertIn(unequal["status"], {"outside", "unresolved"})
        self.assertNotEqual(unequal["reverse"]["status"], "within")

    def test_invalid_inputs_raise_value_error(self):
        point = [(0, 0, 0)]
        invalid_curves = [
            None, [], [(1, 2)], [(1, 2, 3, 4)], [None], [("1", 2, 3)],
            [(0, float("nan"), 1)], [(0, 1, float("inf"))], [(Decimal("-Infinity"), 0, 0)],
        ]
        for curve in invalid_curves:
            for left, right in ((curve, point), (point, curve)):
                with self.subTest(left=left, right=right), self.assertRaises(ValueError):
                    compare(left, right, 0)
        for tolerance in (-1, Fraction(-1, 3), Decimal("NaN"), float("-inf"), "0"):
            with self.subTest(tolerance=tolerance), self.assertRaises(ValueError):
                compare(point, point, tolerance)
        with self.assertRaises(ValueError):
            compare(point, point, 0, max_depth=-1)
        with self.assertRaises(ValueError):
            compare(point, point, 0, max_checks=-1)

    def test_limits_and_fractional_breakpoints(self):
        a = [(0, 0, 0), (3, 0, 0)]
        b = [(0, 0, 0), (1, 0, 0), (3, 0, 0)]
        self.assertEqual(compare(a, b, 0, max_depth=0)["status"], "unresolved")
        self.assertEqual(compare(a, b, 0, max_checks=0)["status"], "unresolved")
        self.assertEqual(compare(a, b, 0, explain=True)["forward"]["cover"], [
            [0, "0", "1/3", 0], [0, "1/3", "1", 1]])

    def test_interior_witness_has_correct_distance(self):
        a = [(0, 0, 0), (2, 0, 0)]
        b = [(0, 0, 0), (1, 1, 0), (2, 0, 0)]
        witness = compare(a, b, Fraction(1, 2))["forward"]["witness"]
        self.assertEqual(witness["point"], ["1", "0", "0"])
        self.assertEqual(witness["distance_squared"], "1/2")

    def test_parallel_axes_against_closed_form(self):
        import random
        rng = random.Random(821)
        for case in range(300):
            left, right = sorted(rng.choices(range(-20, 21), k=2))
            start, end = sorted(rng.choices(range(-20, 21), k=2))
            y, z, tolerance = rng.choices(range(15), k=3)
            a = [(left, 0, 0), (right, 0, 0)]
            b = [(start, y, z), (end, y, z)]
            distance2 = max(abs(left - start), abs(right - end)) ** 2 + y*y + z*z
            expected = "within" if distance2 <= tolerance*tolerance else "outside"
            with self.subTest(case=case):
                self.assertEqual(compare(a, b, tolerance)["status"], expected)


if __name__ == "__main__":
    unittest.main()
