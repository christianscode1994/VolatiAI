from .evidence import seal_claim, pearson


def convert_v4_investigation(investigation):
    """
    Explicit integration contract.

    Requires actual aligned observations.
    Does not infer data from summary statistics.
    """

    required = [
        "source",
        "target",
        "x",
        "y",
    ]

    for field in required:
        if field not in investigation:
            raise ValueError(f"Missing V4 field: {field}")

    x = investigation["x"]
    y = investigation["y"]

    claim = {
        "source": investigation["source"],
        "target": investigation["target"],
        "algorithm": "pearson-r-v1",
        "observations": {
            "x": x,
            "y": y,
        },
        "reported_r": pearson(x, y),
        "v4_origin": investigation.get(
            "investigation_id",
            "unspecified",
        ),
    }

    return seal_claim(claim)
