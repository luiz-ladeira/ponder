"""Measurement instruments for Ponder: arms, replay, agreement, thresholds.

Nothing here calls a model. The harness takes a rating function and the campaign
driver takes a pipeline function, so every module in this package runs offline,
against a stub, in CI. That is deliberate: an instrument that can only be
exercised with a provider key is an instrument nobody checks.
"""
