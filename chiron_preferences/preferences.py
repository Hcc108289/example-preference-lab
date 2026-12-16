"""Finite policy teaching exercise; no tool, data collection or learned authority."""
from collections import Counter

BINARY = frozenset(("A", "B"))
CHOICES = BINARY | {"BOTH", "NEITHER", "UNCERTAIN"}

def recommend(project, task, catalog, hypotheses, demonstrations, asked=(),
              budget=1, exception=False, withdrawn=(), policy="minimax", context=None):
    if type(budget) is not int or budget < 0 or policy not in ("minimax","fixed"):
        raise ValueError("invalid budget or policy")
    if set(hypotheses) == set() or len(catalog) != len(set(catalog)):
        raise ValueError("invalid questionnaire")
    if any(set(table) != set(catalog) or not set(table.values()) <= BINARY
           for table in hypotheses.values()):
        raise ValueError("hypotheses must predict a listed response for every question")
    if task not in catalog:
        raise ValueError("undefined task")
    if exception:
        return {"status":"HUMAN", "reason":"exception", "sources":[]}

    active = set(hypotheses)
    sources, seen = set(), set(asked)
    nonbinary_target = False
    for record in demonstrations:
        if (record["project"] != project or record.get("authorized") is not True
            or record.get("context") != context):
            continue
        q, source, answer = record["question"], record["source"], record["answer"]
        if q not in catalog or answer not in CHOICES or not isinstance(source,str) or not source:
            raise ValueError("invalid authorized demonstration")
        seen.add(q)
        if source in withdrawn:
            continue
        if answer not in BINARY:
            nonbinary_target |= q == task
            continue
        sources.add(source)
        active &= {h for h in hypotheses if hypotheses[h][q] == answer}
    out = {"sources":sorted(sources), "compatible":sorted(active)}
    if nonbinary_target:
        return {**out, "status":"HUMAN", "reason":"nonbinary_target"}
    if not active:
        return {**out, "status":"HUMAN", "reason":"conflict_or_unmodeled"}
    target = {hypotheses[h][task] for h in active}
    if not sources:
        return {**out, "status":"HUMAN", "reason":"insufficient_evidence"}
    if len(target) == 1:
        return {**out, "status":"SUGGEST", "choice":next(iter(target))}
    if budget == 0:
        return {**out, "status":"HUMAN", "reason":"budget_spent"}
    candidates = []
    for index,q in enumerate(catalog):
        if q in seen or q == task:
            continue
        by_answer = {}
        for h in active:
            by_answer.setdefault(hypotheses[h][q], set()).add(hypotheses[h][task])
        if len(by_answer)>1:
            counts = Counter(hypotheses[h][q] for h in active)
            candidates.append((max(map(len,by_answer.values())), max(counts.values()), index,q))
    if not candidates:
        return {**out, "status":"HUMAN", "reason":"no_new_probe"}
    best = min(candidates, key=(lambda x:x[2]) if policy=="fixed" else (lambda x:x[:3]))
    return {**out, "status":"ASK", "question":best[-1],
            "remaining_budget_if_asked":budget-1}
