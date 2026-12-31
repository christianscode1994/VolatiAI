from dataclasses import dataclass
import math


@dataclass(frozen=True)
class ReliabilityVector:
    availability: float
    freshness: float
    completeness: float
    consistency: float
    reproducibility: float

    def validate(self):
        for name, value in vars(self).items():
            if (
                not math.isfinite(value)
                or not 0 <= value <= 1
            ):
                raise ValueError(
                    f"Invalid reliability: {name}"
                )

        return True

    def minimum(self):
        self.validate()
        return min(vars(self).values())

    def geometric_mean(self):
        self.validate()

        product = math.prod(
            vars(self).values()
        )

        return product ** (
            1 / len(vars(self))
        )
