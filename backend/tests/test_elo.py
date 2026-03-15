"""Unit tests for ELO rating functions."""
import pytest

from app.elo import expected_score, k_factor, updated_ratings


# ---------------------------------------------------------------------------
# k_factor tests
# ---------------------------------------------------------------------------


class TestKFactor:
    """Tests for the k_factor function."""

    def test_zero_comparisons(self) -> None:
        """K=40 for a brand-new show (0 comparisons)."""
        assert k_factor(0) == 40

    def test_nine_comparisons(self) -> None:
        """K=40 for shows with 9 comparisons (still < 10)."""
        assert k_factor(9) == 40

    def test_ten_comparisons(self) -> None:
        """K=32 at exactly 10 comparisons (boundary)."""
        assert k_factor(10) == 32

    def test_twentynine_comparisons(self) -> None:
        """K=32 for 29 comparisons (still < 30)."""
        assert k_factor(29) == 32

    def test_thirty_comparisons(self) -> None:
        """K=16 at exactly 30 comparisons (boundary)."""
        assert k_factor(30) == 16

    def test_hundred_comparisons(self) -> None:
        """K=16 for 100 comparisons (well past both thresholds)."""
        assert k_factor(100) == 16


# ---------------------------------------------------------------------------
# expected_score tests
# ---------------------------------------------------------------------------


class TestExpectedScore:
    """Tests for the expected_score function."""

    def test_equal_ratings(self) -> None:
        """Equal ratings produce expected score of 0.5."""
        assert expected_score(1500.0, 1500.0) == pytest.approx(0.5)

    def test_higher_rating_wins(self) -> None:
        """A higher-rated player has expected score > 0.5."""
        assert expected_score(1600.0, 1500.0) > 0.5

    def test_lower_rating_loses(self) -> None:
        """A lower-rated player has expected score < 0.5."""
        assert expected_score(1400.0, 1500.0) < 0.5

    def test_symmetry(self) -> None:
        """E(a, b) + E(b, a) == 1.0."""
        e_a = expected_score(1600.0, 1400.0)
        e_b = expected_score(1400.0, 1600.0)
        assert e_a + e_b == pytest.approx(1.0)

    def test_large_gap(self) -> None:
        """A huge rating gap pushes expected score close to 1."""
        score = expected_score(2000.0, 1000.0)
        assert score > 0.99

    def test_known_value(self) -> None:
        """400-point gap gives expected score ~0.909."""
        score = expected_score(1900.0, 1500.0)
        assert score == pytest.approx(10 / 11, rel=1e-6)


# ---------------------------------------------------------------------------
# updated_ratings tests
# ---------------------------------------------------------------------------


class TestUpdatedRatings:
    """Tests for the updated_ratings function."""

    def test_winner_goes_up(self) -> None:
        """Winner's ELO increases after the match."""
        new_w, new_l = updated_ratings(1500.0, 1500.0, 0, 0)
        assert new_w > 1500.0

    def test_loser_goes_down(self) -> None:
        """Loser's ELO decreases after the match."""
        new_w, new_l = updated_ratings(1500.0, 1500.0, 0, 0)
        assert new_l < 1500.0

    def test_sum_conserved_same_k(self) -> None:
        """When both players share the same K, the total ELO is conserved."""
        new_w, new_l = updated_ratings(1500.0, 1500.0, 5, 5)
        assert new_w + new_l == pytest.approx(3000.0, abs=1e-6)

    def test_upsets_give_bigger_gains(self) -> None:
        """Beating a much higher-rated opponent yields a larger gain."""
        new_w_upset, _ = updated_ratings(1400.0, 1600.0, 5, 5)
        new_w_expected, _ = updated_ratings(1600.0, 1400.0, 5, 5)
        gain_upset = new_w_upset - 1400.0
        gain_expected = new_w_expected - 1600.0
        assert gain_upset > gain_expected

    def test_different_k_factors(self) -> None:
        """When K-factors differ the sum changes but each side moves proportionally."""
        new_w, new_l = updated_ratings(1500.0, 1500.0, 0, 30)
        # winner uses K=40, loser uses K=16 — not zero-sum
        assert new_w > 1500.0
        assert new_l < 1500.0
        # Total is not conserved because K_w != K_l
        assert new_w + new_l != pytest.approx(3000.0)

    def test_same_show_vs_itself(self) -> None:
        """Comparing identical ELOs: winner goes up and loser goes down by equal amounts."""
        elo = 1500.0
        new_w, new_l = updated_ratings(elo, elo, 5, 5)
        # With equal K the deltas are symmetric
        assert new_w - elo == pytest.approx(elo - new_l, abs=1e-6)

    def test_high_comparison_count_smaller_change(self) -> None:
        """High comparison counts (K=16) produce smaller ELO shifts than low counts (K=40)."""
        new_w_low, _ = updated_ratings(1500.0, 1500.0, 0, 0)   # K=40
        new_w_high, _ = updated_ratings(1500.0, 1500.0, 50, 50)  # K=16
        assert new_w_low - 1500.0 > new_w_high - 1500.0
