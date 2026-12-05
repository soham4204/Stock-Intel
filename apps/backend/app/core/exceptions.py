class StockIntelligenceException(Exception):
    """Base exception for all domain errors."""
    def __init__(self, message: str, code: str = "INTERNAL_ERROR"):
        super().__init__(message)
        self.message = message
        self.code = code

class DataValidationError(StockIntelligenceException):
    def __init__(self, message: str):
        super().__init__(message, code="DATA_VALIDATION_ERROR")

class StaleDataError(StockIntelligenceException):
    def __init__(self, message: str = "Market data is stale or unavailable"):
        super().__init__(message, code="STALE_MARKET_DATA")

class RiskRejectedError(StockIntelligenceException):
    def __init__(self, reason: str):
        super().__init__(f"Order rejected by risk engine: {reason}", code=reason)

class InstrumentNotFoundError(StockIntelligenceException):
    def __init__(self, symbol: str):
        super().__init__(f"Instrument '{symbol}' not found", code="INSTRUMENT_NOT_FOUND")

