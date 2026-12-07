import math
import unittest
from types import SimpleNamespace

from nuke_tools.contact import (
    CONTACT_ALPHA, CONTACT_MASK, SECONDARY_CONTACT_MASK, SECONDARY_DISTANCE,
    SECONDARY_FALLOFF, SECONDARY_PROJECTION, find_contact,
)
from nuke_tools.softness import widening_mask


class ContactMatteTests(unittest.TestCase):
    def evaluate(self, expression, **values):
        parent = SimpleNamespace(contact_y=100, contact_band=5,
                                 contact_density=0.5, contact_strength=1)
        return eval(expression, {"__builtins__": {}}, dict(
            parent=parent, a=values.get("a", 1), y=values.get("y", 100.5),
            clamp=lambda value, low, high: max(low, min(high, value)), max=max))

    def test_band_excludes_below_ground_and_lifted_alpha(self):
        for y, expected in ((99.5, 0), (100, 1), (100.5, .9), (102.5, .5), (105, 0), (130.5, 0)):
            self.assertAlmostEqual(self.evaluate(CONTACT_MASK, y=y), expected)

    def test_transparent_and_partial_alpha(self):
        self.assertEqual(self.evaluate(CONTACT_MASK, a=0), 0)
        self.assertEqual(self.evaluate(CONTACT_MASK, a=0.25, y=100), 0.25)
        self.assertEqual(self.evaluate(CONTACT_ALPHA, a=0), 0)
        self.assertEqual(self.evaluate(CONTACT_ALPHA, a=0.5), 0.25)

    def test_strength_can_disable_contact(self):
        parent = SimpleNamespace(contact_density=0.8, contact_strength=0)
        result = eval(CONTACT_ALPHA, {"__builtins__": {}}, dict(
            parent=parent, a=1, clamp=lambda value, low, high: max(low, min(high, value))))
        self.assertEqual(result, 0)

    def test_raised_foot_loses_patch_while_planted_foot_remains(self):
        planted = [self.evaluate(CONTACT_MASK, y=row + .5) for row in range(100, 104)]
        raised = [self.evaluate(CONTACT_MASK, y=row + .5) for row in range(106, 110)]
        self.assertGreater(sum(planted), 0)
        self.assertEqual(sum(raised), 0)

    def test_fade_is_monotonic_above_floor(self):
        samples = [self.evaluate(CONTACT_MASK, y=100 + offset * .5) for offset in range(12)]
        self.assertEqual(samples, sorted(samples, reverse=True))


class SecondaryContactTests(unittest.TestCase):
    def evaluate(self, expression, y, a=1, **overrides):
        settings = dict(contact_y=100, contact_reach=600, contact_projection=0.8,
                        contact_falloff=1, contact_falloff_distance=50)
        settings.update(overrides)
        return eval(expression, {"__builtins__": {}}, dict(
            parent=SimpleNamespace(**settings), a=a, y=y, height=1000,
            abs=abs, max=max, pow=pow, sqrt=math.sqrt,
            clamp=lambda value, low, high: max(low, min(high, value))))

    def test_secondary_matte_keeps_partial_alpha_at_and_below_ground(self):
        for y, expected in ((99.5, 0.25), (100, 0.25), (100.5, 0)):
            self.assertEqual(self.evaluate(SECONDARY_CONTACT_MASK, y, a=0.25), expected)
        self.assertEqual(self.evaluate(SECONDARY_CONTACT_MASK, 99.5, a=0), 0)

    def test_falloff_and_widening_agree_on_projected_distance(self):
        for projection in (-0.8, 0.8):
            for distance in (0, 25, 50, 75):
                with self.subTest(projection=projection, distance=distance):
                    # Reach and projection form a 0.6/0.8 triangle, so each
                    # source pixel from the line travels one projected pixel.
                    settings = dict(contact_projection=projection, falloff_distance=1)
                    self.assertAlmostEqual(
                        self.evaluate(SECONDARY_FALLOFF, 100 - distance, **settings),
                        1 - min(distance / 50, 1))
                    output_y = 100 - projection * distance
                    self.assertAlmostEqual(
                        self.evaluate(SECONDARY_DISTANCE, output_y, **settings), distance)
                    width = 0
                    for stage in range(1, 5):
                        mask = widening_mask(SECONDARY_DISTANCE, stage, "parent.contact_falloff_distance")
                        weight = self.evaluate(mask, output_y, **settings)
                        width = width * (1 - weight) + (stage / 4) * weight
                    self.assertAlmostEqual(width, min(distance / 50, 1))

    def test_zero_projection_has_an_invertible_scale(self):
        self.assertGreater(self.evaluate(SECONDARY_PROJECTION, 100, contact_projection=0), 0)

    def test_falloff_can_be_disabled(self):
        self.assertEqual(self.evaluate(SECONDARY_FALLOFF, 30, contact_falloff=0), 1)


class ContactTests(unittest.TestCase):
    def test_lowest_occupied_row(self):
        rows = [0, 0.0001, 0.03, 0.5, 0]
        self.assertEqual(find_contact(len(rows), rows.__getitem__, 0.001), 2)

    def test_empty_frame(self):
        self.assertIsNone(find_contact(10, lambda row: 0, 0.001))

    def test_moving_silhouette(self):
        for bottom in (0, 12, 4, 19):
            self.assertEqual(find_contact(20, lambda row: 0.1 if row >= bottom else 0, 0.001), bottom)

    def test_threshold_can_reject_noise(self):
        rows = [0.002, 0, 0.1]
        self.assertEqual(find_contact(3, rows.__getitem__, 0.005), 2)

    def test_invalid_inputs(self):
        for height, threshold in ((0, 0.1), (10, 0), (10, 1)):
            with self.assertRaises(ValueError):
                find_contact(height, lambda row: 0, threshold)
