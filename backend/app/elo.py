"""Pure ELO rating functions — no I/O, fully unit-testable."""


def k_factor(comparison_count: int) -> int:
    """Return the K-factor for a given number of prior comparisons.

    Higher K-factor for newer shows means ratings change faster early on
    and stabilise as more comparisons accumulate.
    """
    if comparison_count < 10:
        return 40
    if comparison_count < 30:
        return 32
    return 16


def expected_score(rating_a: float, rating_b: float) -> float:
    """Return the expected score for player A against player B.

    Uses the standard ELO formula:  E_a = 1 / (1 + 10^((R_b - R_a) / 400))
    """
    return 1.0 / (1.0 + 10 ** ((rating_b - rating_a) / 400))


def updated_ratings(
    winner_elo: float,
    loser_elo: float,
    winner_comparisons: int,
    loser_comparisons: int,
) -> tuple[float, float]:
    """Compute updated ELO ratings after the winner beats the loser.

    Returns (new_winner_elo, new_loser_elo).
    Each side uses its own K-factor based on its comparison count.
    """
    k_w = k_factor(winner_comparisons)
    k_l = k_factor(loser_comparisons)
    e_w = expected_score(winner_elo, loser_elo)
    new_winner = winner_elo + k_w * (1 - e_w)
    new_loser = loser_elo + k_l * (0 - (1 - e_w))
    return new_winner, new_loser
