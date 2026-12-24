import math

TRANSFORMS = {
    "price": "relative",
    "temperature": "difference",
    "interest_rate": "difference",
    "count": "difference",
    "cumulative": "difference",
    "unknown": "difference",
}

def transform(previous, current, metric_type):
    if not all(isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) for x in (previous,current)):
        return None
    mode=TRANSFORMS.get(metric_type,"difference")
    if mode=="relative":
        if previous==0: return None
        return (current-previous)/abs(previous)
    return current-previous
