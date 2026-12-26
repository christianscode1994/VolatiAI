from intelligence_v5.integration.v4_adapter import (
    convert_v4_investigation,
)


def example_snapshot():
    investigation = {
        "investigation_id": "synthetic-test",
        "source": "sector-a",
        "target": "sector-b",
        "x": [1, 2, 3, 4, 5, 6, 7, 8],
        "y": [2, 4, 5, 8, 9, 12, 13, 15],
    }

    return {
        "schema": "volatiai-v5-snapshot",
        "claims": [
            convert_v4_investigation(investigation)
        ],
    }
