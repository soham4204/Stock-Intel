from datetime import datetime, timedelta

from app.integrations.brokers.base import CandleData
from app.modules.ml.train_ranker import build_rows, train_from_candles, load_meta, ARTIFACT_DIR


def _series(symbol_bias: float, n: int = 160) -> list:
    candles = []
    price = 100.0
    start = datetime(2024, 1, 1)
    for i in range(n):
        price = max(10.0, price * (1.0 + symbol_bias + ((i % 7) - 3) * 0.002))
        candles.append(CandleData(
            timestamp=start + timedelta(days=i),
            open=price * 0.99,
            high=price * 1.02,
            low=price * 0.98,
            close=price,
            volume=100000 + i * 100,
        ))
    return candles


def test_last_horizon_sessions_are_unlabeled():
    candles = _series(0.001, 80)
    rows = build_rows({"AAA": candles}, candles)
    last_labeled = datetime.fromisoformat(rows[-1]["date"])
    last_bar = candles[-1].timestamp
    assert (last_bar - last_labeled).days >= 10


def test_shuffled_fit_does_not_replace_a_better_artifact(tmp_path, monkeypatch):
    import app.modules.ml.train_ranker as trainer

    monkeypatch.setattr(trainer, "ARTIFACT_DIR", tmp_path)
    panel = {name: _series(bias) for name, bias in (("AAA", 0.004), ("BBB", -0.003), ("CCC", 0.002))}
    nifty = _series(0.001, 160)
    first = train_from_candles(panel, nifty, replace_if_better=False)
    assert first["saved"] is True
    assert (tmp_path / "model_meta.json").exists()
    kept = load_meta()
    # A worse reported IC must not overwrite.
    from app.modules.ml.train_ranker import save_artifacts
    replaced = save_artifacts({"oos_ic": kept["oos_ic"] - 1, "oos_auc": 0.5, "oos_top_decile_precision": 0.1, "n_rows": 1, "n_test": 1, "regressor": None, "classifier": None}, replace_if_better=True)
    assert replaced is False
    assert load_meta()["oos_ic"] == kept["oos_ic"]
