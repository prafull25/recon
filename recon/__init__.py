"""Payment reconciliation system.

Matches incoming payments against outstanding receivables (invoices today,
bills tomorrow) in a three-phase pipeline driven by config.json.
"""
