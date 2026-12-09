"""The metric names a PromQL expression selects, without a PromQL parser.

Good enough for the dashboards in this repository: it drops strings, label
matchers, ranges and grouping clauses, then keeps every identifier that is not
a function call, a keyword or a number.
"""

import re

_KEYWORDS = {
    "and",
    "or",
    "unless",
    "by",
    "without",
    "on",
    "ignoring",
    "group_left",
    "group_right",
    "bool",
    "offset",
}


def metric_names(expr: str) -> set[str]:
    text = re.sub(r'"(?:\\.|[^"\\])*"', "", expr)
    text = re.sub(r"\{[^}]*\}", "", text)
    text = re.sub(r"\[[^\]]*\]", "", text)
    text = re.sub(r"\b(?:by|without|on|ignoring|group_left|group_right)\s*\([^)]*\)", "", text)
    names = re.findall(r"(?<![\w.])([A-Za-z_:][\w:]*)(?![\w:]|\s*\()", text)
    return {n for n in names if n not in _KEYWORDS and not re.fullmatch(r"[0-9.eE+-]+|Inf|NaN", n)}
