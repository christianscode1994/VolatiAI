from intelligence_v6.lifecycle.engine import (
    analyze,
)


def attach_lifecycle(metadata_index, snapshots):
    lifecycle = analyze(snapshots)

    index = {
        (
            item["source"],
            item["target"],
            item["relation"],
        ): item
        for item in lifecycle["relationships"]
    }

    for relationship in metadata_index["relationships"]:
        identity = relationship["identity"]

        key = (
            identity["source"],
            identity["target"],
            identity["relation"],
        )

        historical = index.get(key)

        if historical is None:
            relationship["lifecycle"]["status"] = (
                "not_observed_in_available_history"
            )
            continue

        relationship["lifecycle"].update({
            "first_observed":
                historical["first_observed"],
            "last_evaluated":
                historical["last_observed"],
            "status": (
                "historically_present"
                if historical["currently_present"]
                else "historically_removed"
            ),
            "changes": [],
            "persistence_fraction":
                historical["persistence_fraction"],
            "reappearance_count":
                historical["reappearance_count"],
        })

    return metadata_index
