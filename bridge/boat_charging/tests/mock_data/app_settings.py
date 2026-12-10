MOCK_RESPONSE = [
    {"name": "PreAuthorizationAmount", "value": "45"},
    {"name": "SessionExpiryHours", "value": "20"},
    {"name": "SessionExpiryWarningHours", "value": "2"},
    {"name": "SessionExpiryWarningHours", "value": "2"},
    {"name": "StandardFine", "value": "1"},
    {"name": "VatFraction", "value": "1.21"},
]

MOCK_RESPONSE_MISSING_FIELDS = [
    {"name": "PreAuthorizationAmount", "value": "45"},
    {"name": "SessionCleanupEnabled", "value": "true"},
    {"name": "SessionExpiryHours", "value": "20"},
    # Missing SessionExpiryWarningHours and StandardFine
]
