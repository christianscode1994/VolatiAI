from dataclasses import dataclass
from urllib.parse import urlparse


@dataclass(frozen=True)
class CollectorContract:
    identifier: str
    endpoint: str
    schema_version: str
    metric: str
    unit: str
    license: str
    freshness_hours: int
    retry_limit: int
    rate_limit_per_day: int
    worker_egress_verified: bool

    def validate(self):
        required = [
            self.identifier,
            self.endpoint,
            self.schema_version,
            self.metric,
            self.unit,
            self.license,
        ]

        if not all(required):
            raise ValueError(
                "Incomplete collector contract"
            )

        parsed = urlparse(self.endpoint)

        if parsed.scheme != "https":
            raise ValueError(
                "Collector endpoint must use HTTPS"
            )

        if self.freshness_hours <= 0:
            raise ValueError(
                "Invalid freshness expectation"
            )

        if self.retry_limit < 0:
            raise ValueError(
                "Invalid retry limit"
            )

        if self.rate_limit_per_day <= 0:
            raise ValueError(
                "Invalid rate limit"
            )

        if not self.worker_egress_verified:
            raise ValueError(
                "Worker egress not verified"
            )

        return True
