from enum import Enum


class CollectionStatus(str, Enum):
    UNAVAILABLE = "source_unavailable"
    HTTP_FAILURE = "http_failure"
    SCHEMA_CHANGED = "schema_changed"
    MISSING = "observation_missing"
    UNCHANGED = "observation_unchanged"
    REVISED = "observation_revised"
    SUCCESS = "collection_successful"


def classify_collection(
    *,
    reachable,
    http_ok,
    schema_ok,
    observation_present,
    changed,
    revised=False,
):
    if not reachable:
        return CollectionStatus.UNAVAILABLE

    if not http_ok:
        return CollectionStatus.HTTP_FAILURE

    if not schema_ok:
        return CollectionStatus.SCHEMA_CHANGED

    if not observation_present:
        return CollectionStatus.MISSING

    if revised:
        return CollectionStatus.REVISED

    if not changed:
        return CollectionStatus.UNCHANGED

    return CollectionStatus.SUCCESS
