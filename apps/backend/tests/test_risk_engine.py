import pytest
from app.modules.risk.position_sizing import RiskEngine

def test_risk_engine_valid_position():
    # Equity = 100,000, 0.5% risk = 500 risk budget
    # Entry = 500, Stop Loss = 480 (risk per share = 20)
    # Target = 540 (1:2 Risk/Reward)
    # Expected quantity: 500 // 20 = 25 shares
    res = RiskEngine.calculate_position(
        equity=100000.0,
        entry_price=500.0,
        stop_loss=480.0,
        target_price=540.0,
        risk_fraction=0.005,
        min_risk_reward=2.0
    )
    assert res.allowed is True
    assert res.quantity == 25
    assert res.capital_required == 12500.0 # 25 * 500
    assert res.risk_amount == 500.0
    assert res.rejection_reason is None

def test_risk_engine_reject_invalid_stop_loss():
    # Stop loss >= Entry price
    res = RiskEngine.calculate_position(
        equity=100000.0,
        entry_price=500.0,
        stop_loss=505.0,
        target_price=550.0
    )
    assert res.allowed is False
    assert res.quantity == 0
    assert res.rejection_reason == "INVALID_STOP_LOSS"

def test_risk_engine_reject_poor_risk_reward():
    # Risk per share = 500 - 480 = 20
    # Reward per share = 510 - 500 = 10 (R:R is 0.5, needs 2.0)
    res = RiskEngine.calculate_position(
        equity=100000.0,
        entry_price=500.0,
        stop_loss=480.0,
        target_price=510.0,
        min_risk_reward=2.0
    )
    assert res.allowed is False
    assert res.rejection_reason == "POOR_RISK_REWARD"

def test_risk_engine_insufficient_cash():
    # Quantity would be 25 shares at ₹500 = ₹12,500, but only ₹200 available
    res = RiskEngine.calculate_position(
        equity=100000.0,
        entry_price=500.0,
        stop_loss=480.0,
        target_price=540.0,
        available_cash=200.0
    )
    assert res.allowed is False
    assert res.rejection_reason == "INSUFFICIENT_CASH"

def test_risk_engine_exact_icici_case():
    # ICICIBANK: Entry 1424.50, SL 1364.48, Target 1 1565.90, Target 2 1633.04
    # Risk per share = 60.02
    # At ₹100,000 equity and 0.5% risk = ₹500 budget
    # Quantity = 500 // 60.02 = 8 shares (or 7 if capital capped at 10,000)
    res = RiskEngine.calculate_position(
        equity=100000.0,
        entry_price=1424.50,
        stop_loss=1364.48,
        target_price=1565.90,
        target_2=1633.04,
        risk_fraction=0.005,
        available_cash=10000.0 # Capped at 10k capital
    )
    assert res.allowed is True
    assert res.quantity == 7 # Affordable 10000 // 1424.50 = 7
    assert res.capital_required == 9971.50 # 7 * 1424.50
    assert res.risk_amount == 420.14       # 7 * 60.02
    assert res.statutory_charges is not None
    assert res.statutory_charges.dp_charges == 15.34
    assert len(res.gtt_oco_plans) == 2 # 2 OCO legs (3 shares and 4 shares)

