"""Reads a submitted design document. Plain Python: no Django, no model calls, no scoring.

The browser has its own copy of these rules for the live preview. tests/golden/design_documents.json
holds its answers, and the two must agree, except that this one caps the number of arrows and accepts
any line ending.
"""
