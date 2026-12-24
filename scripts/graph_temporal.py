import math
from graph_statistics import pearson

def lag1(values):
    if len(values)<4: return None
    return pearson(values[:-1],values[1:])

def effective_n(a,b):
    n=len(a)
    if n!=len(b) or n<4: return None
    x=lag1(a); y=lag1(b)
    if x is None or y is None: return n
    product=x*y
    denominator=1+product
    if denominator<=0: return None
    estimate=n*(1-product)/denominator
    return max(3.0,min(float(n),estimate))

def rolling_correlations(a,b,window=20):
    if len(a)!=len(b) or window<4: return []
    result=[]
    for i in range(window,len(a)+1):
        r=pearson(a[i-window:i],b[i-window:i])
        if r is not None: result.append(r)
    return result

def temporal_quality(a,b):
    if len(a)!=len(b) or len(a)<4: return None
    values=rolling_correlations(a,b,min(20,len(a)))
    return {
        "observations":len(a),
        "effective_n":effective_n(a,b),
        "lag1_a":lag1(a),
        "lag1_b":lag1(b),
        "rolling_min":min(values) if values else None,
        "rolling_max":max(values) if values else None,
        "rolling_windows":len(values),
    }
