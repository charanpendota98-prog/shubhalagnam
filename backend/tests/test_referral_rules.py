"""Tests for backend/referral_rules.py (plan v2.3 constants, pure functions).

These pin the locked money math: flat Rs.50 commission, one-time achievement
bonuses, badge boundaries, signup-credit bounds and the margin invariants.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import referral_rules as R  # noqa: E402


class TestCommission(unittest.TestCase):
    def test_flat_5000_for_every_count(self):
        for n in range(0, 1001):
            self.assertEqual(R.commission_for(n), 5000, "count %d" % n)

    def test_hard_cap(self):
        self.assertEqual(R.COMMISSION_HARD_CAP_PAISE, 5000)
        self.assertLessEqual(R.COMMISSION_PER_PAID_REFERRAL_PAISE,
                             R.COMMISSION_HARD_CAP_PAISE)

    def test_override_can_only_lower(self):
        self.assertEqual(R.commission_for(0, 3000), 3000)   # lower wins
        self.assertEqual(R.commission_for(0, 999999), 5000)  # raise clamped
        self.assertEqual(R.commission_for(7, 0), 0)

    def test_override_rejects_negative_and_non_int(self):
        with self.assertRaises(ValueError):
            R.commission_for(0, -1)
        with self.assertRaises(TypeError):
            R.commission_for(0, "5000")

    def test_count_validation(self):
        with self.assertRaises(ValueError):
            R.commission_for(-1)
        with self.assertRaises(TypeError):
            R.commission_for(True)


class TestAchievements(unittest.TestCase):
    TABLE = {5: 10000, 10: 15000, 15: 20000, 25: 30000, 50: 50000, 100: 100000}

    def test_constants_match_locked_table(self):
        self.assertEqual(R.ACHIEVEMENTS_PAISE, self.TABLE)
        self.assertEqual(R.ACHIEVEMENT_HARD_CAPS_PAISE, self.TABLE)

    def test_due_exact_thresholds_only(self):
        for n in range(0, 1001):
            expected = self.TABLE.get(n, 0)
            self.assertEqual(R.achievement_due(n), expected, "count %d" % n)

    def test_due_override_lower_only(self):
        self.assertEqual(R.achievement_due(5, {5: 5000}), 5000)
        self.assertEqual(R.achievement_due(5, {5: 999999}), 10000)  # raise clamped
        self.assertEqual(R.achievement_due(10, {5: 5000}), 15000)   # other row untouched
        with self.assertRaises(ValueError):
            R.achievement_due(5, {5: -1})

    def test_expected_thresholds(self):
        self.assertEqual(R.achievements_expected(0), [])
        self.assertEqual(R.achievements_expected(4), [])
        self.assertEqual(R.achievements_expected(5), [5])
        self.assertEqual(R.achievements_expected(14), [5, 10])
        self.assertEqual(R.achievements_expected(24), [5, 10, 15])
        self.assertEqual(R.achievements_expected(25), [5, 10, 15, 25])
        self.assertEqual(R.achievements_expected(100), [5, 10, 15, 25, 50, 100])
        self.assertEqual(R.achievements_expected(1000), [5, 10, 15, 25, 50, 100])

    def test_total_bonus(self):
        self.assertEqual(R.total_bonus_for(5), 10000)
        self.assertEqual(R.total_bonus_for(10), 25000)
        self.assertEqual(R.total_bonus_for(15), 45000)
        self.assertEqual(R.total_bonus_for(25), 75000)
        self.assertEqual(R.total_bonus_for(50), 125000)
        self.assertEqual(R.total_bonus_for(100), 225000)
        self.assertEqual(R.total_bonus_for(1000), 225000)  # capped, no repeats

    def test_total_earned(self):
        self.assertEqual(R.total_earned_for(0), 0)
        self.assertEqual(R.total_earned_for(5), 35000)
        self.assertEqual(R.total_earned_for(100), 725000)
        self.assertEqual(R.total_earned_for(1000), 5000 * 1000 + 225000)

    def test_next_achievement(self):
        self.assertEqual(R.next_achievement(0), (5, 10000))
        self.assertEqual(R.next_achievement(4), (5, 10000))
        self.assertEqual(R.next_achievement(5), (10, 15000))
        self.assertEqual(R.next_achievement(14), (15, 20000))
        self.assertEqual(R.next_achievement(99), (100, 100000))
        self.assertIsNone(R.next_achievement(100))
        self.assertIsNone(R.next_achievement(1000))

    def test_key_format_has_generation(self):
        key = R.ACHIEVEMENT_KEY_FORMAT.format(referrer="U1", N=5, generation=2)
        self.assertEqual(key, "achievement:U1:5:2")
        self.assertIn("generation", R.ACHIEVEMENT_KEY_FORMAT)


class TestBadges(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(R.badge_for(0), "Starter")
        self.assertEqual(R.badge_for(4), "Starter")
        self.assertEqual(R.badge_for(5), "Rising")
        self.assertEqual(R.badge_for(14), "Rising")
        self.assertEqual(R.badge_for(15), "Pro")
        self.assertEqual(R.badge_for(24), "Pro")
        self.assertEqual(R.badge_for(25), "Elite")
        self.assertEqual(R.badge_for(99), "Elite")
        self.assertEqual(R.badge_for(100), "Legend")
        self.assertEqual(R.badge_for(1000), "Legend")


class TestSignupCredit(unittest.TestCase):
    def test_constants(self):
        self.assertEqual(R.SIGNUP_CREDIT_MIN_PAISE, 1000)
        self.assertEqual(R.SIGNUP_CREDIT_MAX_PAISE, 2000)
        self.assertEqual(R.SIGNUP_CREDIT_EXPIRY_DAYS, 90)
        self.assertTrue(R.SIGNUP_CREDIT_VESTS_WITH_FIRST_PAID_REFERRAL)
        self.assertFalse(R.SIGNUP_CREDIT_STANDALONE_WITHDRAWABLE)
        self.assertEqual(R.SIGNUP_CREDIT_MONTHLY_EXPOSURE_CAP_PAISE, 1_000_000)
        self.assertFalse(R.SIGNUP_CREDIT_FEATURE_FLAG_DEFAULT)
        self.assertIn("generation", R.SIGNUP_CREDIT_KEY_FORMAT)

    def test_bounds_and_whole_rupees(self):
        for draw in (-5000, 0, 999, 1000, 1050, 1555, 1999, 2000, 2001, 99999):
            amt = R.signup_credit_amount(draw)
            self.assertGreaterEqual(amt, 1000)
            self.assertLessEqual(amt, 2000)
            self.assertEqual(amt % 100, 0)

    def test_uniform_set_average_1500(self):
        # The 11 whole-rupee values in Rs.10..Rs.20 average to Rs.15.
        values = [R.signup_credit_amount(v) for v in range(1000, 2001, 100)]
        self.assertEqual(len(set(values)), 11)
        self.assertEqual(sum(values) // len(values), 1500)

    def test_rejects_non_int(self):
        with self.assertRaises(TypeError):
            R.signup_credit_amount("1500")


class TestMarginInvariants(unittest.TestCase):
    NET = R.NET_REVENUE_PER_S99_PAISE  # 8160

    def test_net_constant(self):
        self.assertEqual(self.NET, 8160)

    def test_margin_never_negative_1_to_1000(self):
        for n in range(1, 1001):
            margin = self.NET * n - R.total_earned_for(n)
            self.assertGreaterEqual(margin, 0, "count %d" % n)

    def test_margin_exact_at_thresholds(self):
        expected = {5: 5800, 10: 6600, 15: 2400, 25: 4000, 50: 33000, 100: 91000}
        for n, margin in expected.items():
            self.assertEqual(self.NET * n - R.total_earned_for(n), margin,
                             "count %d" % n)

    def test_thinnest_points_are_15_and_25(self):
        margins = {n: self.NET * n - R.total_earned_for(n) for n in range(1, 1001)}
        self.assertEqual(min(margins.values()), 2400)
        self.assertEqual(margins[15], 2400)
        self.assertEqual(margins[25], 4000)

    def test_worst_case_cost_zero_before_first_sale(self):
        self.assertEqual(R.worst_case_lifetime_cost_paise(0), 0)

    def test_worst_case_average_cost_capped(self):
        for n in range(1, 1001):
            avg = R.worst_case_lifetime_cost_paise(n) / n
            self.assertLessEqual(avg, 8200, "count %d" % n)
        # Peak average cost: 122000 / 15 ~= 8133 paise.
        self.assertEqual(R.worst_case_lifetime_cost_paise(15), 122000)
        self.assertEqual(round(R.worst_case_lifetime_cost_paise(15) / 15), 8133)

    def test_margin_with_signup_credit_never_negative(self):
        for n in range(1, 1001):
            margin = self.NET * n - R.worst_case_lifetime_cost_paise(n)
            self.assertGreaterEqual(margin, 0, "count %d" % n)
        # Exact minimum: 400 paise at N=15.
        margins = {n: self.NET * n - R.worst_case_lifetime_cost_paise(n)
                   for n in range(1, 1001)}
        self.assertEqual(min(margins.values()), 400)
        self.assertEqual(margins[15], 400)


class TestModulePurity(unittest.TestCase):
    def test_no_side_effect_state(self):
        # Module must not touch env/files: constants only.
        self.assertEqual(R.SHOP_REFERRAL_TRACK, "influencer")
        self.assertEqual(R.QUALIFYING_PLANS, frozenset({"S_99", "S_199", "S_299", "S_499"}))
        self.assertEqual(R.MIN_QUALIFYING_AMOUNT_PAISE, 9900)
        self.assertTrue(R.ONE_COMMISSION_PER_REFERRED_MEMBER)


if __name__ == "__main__":
    unittest.main()
