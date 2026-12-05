from datetime import date

from app.modules.ml.review import realized_return


def test_outcome_waits_for_ten_later_sessions():
    series = [(date(2026, 1, d), 100.0 + d) for d in range(1, 11)]
    assert realized_return(series, date(2026, 1, 1)) is None
    full = [(date(2026, 1, d), 100.0 + d) for d in range(1, 20)]
    outcome = realized_return(full, date(2026, 1, 1))
    assert outcome is not None
    assert abs(outcome - ((111.0 / 101.0) - 1.0)) < 1e-9
