import json
from pathlib import Path
from graph_metrics import transform
from graph_temporal import temporal_quality
from graph_statistics import pearson, benjamini_hochberg, correlation_pvalue

def load_registry(path):
    data=json.loads(Path(path).read_text())
    if data.get("default")!="unknown": raise ValueError("Unsafe registry default")
    return data["metrics"]

def paired(a,b,kind_a,kind_b):
    common=sorted(set(a)&set(b))
    x=[];y=[]
    for previous,current in zip(common,common[1:]):
        from datetime import date
        if (date.fromisoformat(current)-date.fromisoformat(previous)).days!=1: continue
        va=transform(a[previous],a[current],kind_a)
        vb=transform(b[previous],b[current],kind_b)
        if va is None or vb is None: continue
        x.append(va);y.append(vb)
    return x,y

def analyze(a,b,kind_a,kind_b):
    x,y=paired(a,b,kind_a,kind_b)
    if len(x)<30: return None
    r=pearson(x,y)
    if r is None: return None
    q=temporal_quality(x,y)
    return {"corr":r,"n":len(x),"p_value":correlation_pvalue(r,len(x)),"temporal":q,"causal":False}


def build_graph(histories, registry, threshold=0.8, alpha=0.05):
    from itertools import combinations

    names=sorted(
        name for name in histories
        if name in registry
        and registry[name].get("type")!="unknown"
        and registry[name].get("frequency")=="daily"
    )

    candidates=[]

    for a,b in combinations(names,2):
        ma=registry[a]
        mb=registry[b]

        result=analyze(
            histories[a],
            histories[b],
            ma["type"],
            mb["type"]
        )

        if result is None:
            continue

        if result["p_value"] is None:
            continue

        candidates.append((a,b,result))

    pvalues=[r["p_value"] for _,_,r in candidates]
    qvalues=benjamini_hochberg(pvalues)

    edges=[]

    for (a,b,result),q in zip(candidates,qvalues):
        if abs(result["corr"])<threshold or q>alpha:
            continue

        temporal=result["temporal"]

        edges.append({
            "a":a,
            "b":b,
            "corr":round(result["corr"],6),
            "n":result["n"],
            "p_value":result["p_value"],
            "q_value":q,
            "relation":"statistical_association",
            "causal":False,
            "effective_n":temporal["effective_n"],
            "lag1_a":temporal["lag1_a"],
            "lag1_b":temporal["lag1_b"],
            "rolling_min":temporal["rolling_min"],
            "rolling_max":temporal["rolling_max"],
            "rolling_windows":temporal["rolling_windows"],
            "metric_type_a":registry[a]["type"],
            "metric_type_b":registry[b]["type"],
            "frequency_a":registry[a]["frequency"],
            "frequency_b":registry[b]["frequency"],
            "p_value_method":"fisher_z_approximation",
            "effective_n_method":"lag1_diagnostic_only"
        })

    adjacency={name:set() for name in names}

    for edge in edges:
        adjacency[edge["a"]].add(edge["b"])
        adjacency[edge["b"]].add(edge["a"])

    visited=set()
    components=[]

    for node in names:
        if node in visited:
            continue

        stack=[node]
        component=[]

        while stack:
            current=stack.pop()

            if current in visited:
                continue

            visited.add(current)
            component.append(current)

            stack.extend(adjacency[current]-visited)

        if len(component)>1:
            components.append(sorted(component))

    components.sort(key=lambda c:(-len(c),c))

    clusters=[
        {"id":f"cluster_{i}","members":members}
        for i,members in enumerate(components)
    ]

    sector_to_cluster={
        member:cluster["id"]
        for cluster in clusters
        for member in cluster["members"]
    }

    graph={
        "schema_version":3,
        "nodes":names,
        "edges":edges,
        "clusters":clusters,
        "sector_to_cluster":sector_to_cluster,
        "threshold":threshold,
        "fdr_alpha":alpha,
        "tested_pairs":len(candidates),
        "excluded_unclassified":sorted(
            set(histories)-set(names)
        )
    }

    validate_graph(graph)

    return graph


def validate_graph(graph):
    nodes=graph["nodes"]
    ids=set(nodes)

    if len(nodes)!=len(ids):
        raise ValueError("Duplicate nodes")

    seen=set()

    for edge in graph["edges"]:
        a,b=edge["a"],edge["b"]

        if a not in ids or b not in ids or a==b:
            raise ValueError("Invalid edge")

        key=tuple(sorted((a,b)))

        if key in seen:
            raise ValueError("Duplicate edge")

        seen.add(key)

        if not -1<=edge["corr"]<=1:
            raise ValueError("Invalid correlation")

        if not 0<=edge["p_value"]<=1:
            raise ValueError("Invalid p-value")

        if not 0<=edge["q_value"]<=1:
            raise ValueError("Invalid q-value")

    return True


def compare_graphs(candidate, previous):
    return {
        "previous_nodes":len(previous["nodes"]),
        "candidate_nodes":len(candidate["nodes"]),
        "previous_edges":len(previous["edges"]),
        "candidate_edges":len(candidate["edges"]),
        "node_delta":len(candidate["nodes"])-len(previous["nodes"]),
        "edge_delta":len(candidate["edges"])-len(previous["edges"])
    }
