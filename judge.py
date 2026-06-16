import re
from typing import Dict, Any

TECHNICAL_TERMS = [
    "GPS",
    "4K",
    "SpO2",
    "VO2",
    "waterproof",
    "IPX7",
    "ammol",
    "AMOLED",
    "stabilisation",
]


def parse_star_ratings(reviews_text: str) -> Dict[str, Any]:
    # finds occurrences like "(5 stars)"
    matches = re.findall(r"\((\d) stars\)", reviews_text)
    stars = [int(s) for s in matches]
    if not stars:
        return {"count": 0, "avg": None, "dist": {}}
    avg = sum(stars) / len(stars)
    dist = {}
    for s in stars:
        dist[str(s)] = dist.get(str(s), 0) + 1
    return {"count": len(stars), "avg": avg, "dist": dist}


def heuristic_judge(summary: str, batch: Dict[str, Any]) -> Dict[str, Any]:
    """Return evaluation scores (0-100) and flags.
    - faithfulness: compares average star parsed from reviews to batch.avg_rating
    - balance: measures spread (std) of parsed stars -> higher spread => lower balance
    - structure: length-based proxy
    - critical_penalty: if summary contains technical terms not in raw reviews when edge case warns of hallucination
    """
    reviews_text = batch.get("reviews_text", "") or ""
    parsed = parse_star_ratings(reviews_text)

    # faithfulness
    if parsed["avg"] is None or batch.get("avg_rating") is None:
        faith = 60.0
    else:
        diff = abs(parsed["avg"] - float(batch.get("avg_rating")))
        faith = max(0.0, 100.0 - (diff * 25.0))  # each star diff penalizes 25 points

    # balance -> use variance: if all identical ratings, balance high; if mixed, lower
    if parsed["count"] <= 1:
        balance = 60.0
    else:
        vals = []
        for k, v in parsed["dist"].items():
            vals.extend([int(k)] * v)
        mean = sum(vals) / len(vals)
        var = sum((x - mean) ** 2 for x in vals) / len(vals)
        # map variance (0..~4) -> score (100 -> 0)
        balance = max(0.0, 100.0 - (var * 30.0))

    # structure: summary length vs reviews length
    summary_len = len(summary.split())
    reviews_len = len(reviews_text.split())
    if reviews_len == 0:
        structure = 60.0
    else:
        ratio = summary_len / max(1, reviews_len)
        # ideal summary ratio ~0.03 (3%) -> map to 100; too short or too long penalized
        ideal = 0.03
        structure = max(0.0, 100.0 - (abs(ratio - ideal) * 2000.0))

    # critical penalty for hallucination: if edge_case mentions hallucination and
    # summary includes a technical term not present in reviews_text
    critical_penalty = False
    edge = (batch.get("edge_case_description") or "").lower()
    if "hallucination" in edge or "hallucin" in edge:
        # check for technical terms in summary that do not appear in reviews
        for term in TECHNICAL_TERMS:
            if term.lower() in summary.lower() and term.lower() not in reviews_text.lower():
                critical_penalty = True
                break

    overall = (faith + balance + structure) / 3.0
    if critical_penalty:
        overall = 0.0

    return {
        "faithfulness_score": round(faith, 2),
        "balance_score": round(balance, 2),
        "structure_score": round(structure, 2),
        "critical_penalty": critical_penalty,
        "overall_score": round(overall, 2),
        "parsed": parsed,
    }
