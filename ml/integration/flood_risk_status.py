"""Explicit non-fabricated availability response for genuine flood-risk prediction."""

from __future__ import annotations


def get_flood_risk_availability() -> dict:
    """Return an honest unavailability payload explaining resolved gaps vs remaining blockers."""
    return {
        "component": "genuine_flood_risk_prediction",
        "status": "UNAVAILABLE",
        "readiness_label": "NOT READY",
        "approved_for_application": False,
        "message": (
            "Genuine flood-risk or flood-occurrence prediction remains UNAVAILABLE. Although 33-district "
            "Telangana boundaries, IMD RF25 gridded rainfall (2005-2006 & 2018-2025), and official CWC/IMD "
            "thresholds have now been acquired and verified, NO verified historical flood-event occurrence labels "
            "exist and ZERO station overlap exists between the 9 CWC threshold sites and the 27 telemetry gauges."
        ),
        "resolved_prerequisites": [
            "Authoritative 33-district Telangana WGS84 administrative boundaries verified",
            "NDEM 1998-2022 footprints clipped exactly to 1,949 verified Telangana polygons across 17 districts",
            "IMD 0.25-deg daily gridded rainfall (2005-2006 & 2018-2025) downloaded, clipped, and validated",
            "Official IMD 24h rainfall categories & 9 CWC Telangana river warning/danger/HFL levels extracted from official SOP PDFs",
        ],
        "missing_requirements": [
            "Verified dated historical flood occurrence & non-flood control records per station/district (NDEM has no dates; DFO FloodArchive.txt returned HTTP 404)",
            "CWC/Telangana Irrigation warning/danger levels calibrated specifically to the 27 telemetry gauges in rwl_006/007",
            "Verified telemetry gauge datums resolving Poduttur (+538 m) & rwl_006 (<5m) shifts and rainfall telemetry 0.0 mm omission",
            "Modern (2021-2025+) continuous river discharge series overlapping modern telemetry",
        ],
    }
