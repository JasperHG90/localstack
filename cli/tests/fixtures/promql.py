"""PromQL helpers for the dashboard and alert tests.

`metric_names` lists the metric names an expression selects, without a PromQL
parser. Good enough for the dashboards and alerts in this repository: it drops
strings, label matchers, ranges and grouping clauses, then keeps every
identifier that is not a function call, a keyword or a number.

`evaluate` and `firing_labels` run the subset of PromQL the alert files use.
"""

import json
import re
from collections.abc import Callable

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


# ---- a small instant-query evaluator, for the alert rules ----
#
# It covers the PromQL the alert files use: selectors with matchers, the
# arithmetic, comparison and set operators with bool, on() and ignoring(),
# sum/min/max/avg/count with by(), and a few functions. Range functions return
# the value fed for their series, so a test feeds what increase() or rate()
# would have returned. absent() and absent_over_time() ignore their range;
# tests read the range from the query text. `m offset 1h` reads the series fed
# under the name "m offset 1h".

Labels = frozenset[tuple[str, str]]
Vector = list[tuple[Labels, float]]

_TOKEN = re.compile(
    r"\s*(?:(?P<num>\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|(?P<str>\"(?:\\.|[^\"\\])*\")"
    r"|(?P<op>==|!=|=~|!~|>=|<=|[-+*/(){}\[\],<>=])|(?P<id>[A-Za-z_:][\w:]*))"
)
_PRECEDENCE = {
    "or": 1,
    "and": 2,
    "unless": 2,
    "==": 3,
    "!=": 3,
    ">": 3,
    "<": 3,
    ">=": 3,
    "<=": 3,
    "+": 4,
    "-": 4,
    "*": 5,
    "/": 5,
}
_AGGREGATIONS = {"sum", "min", "max", "avg", "count"}
_RANGE_FUNCTIONS = {"rate", "increase", "avg_over_time", "min_over_time", "last_over_time"}


def _tokens(expr: str) -> list[str]:
    out, pos = [], 0
    while pos < len(expr.rstrip()):
        match = _TOKEN.match(expr, pos)
        if not match or match.end() == pos:
            raise ValueError(f"cannot read {expr[pos:]!r}")
        out.append(match.group(match.lastgroup or ""))
        pos = match.end()
    return out


def _without_name(labels: Labels) -> Labels:
    return frozenset((k, v) for k, v in labels if k != "__name__")


def _compare(op: str, a: float, b: float) -> bool:
    return {
        "==": a == b,
        "!=": a != b,
        ">": a > b,
        "<": a < b,
        ">=": a >= b,
        "<=": a <= b,
    }[op]


def _arith(op: str, a: float, b: float) -> float:
    if op == "/":
        return a / b if b else float("inf")
    return {"+": a + b, "-": a - b, "*": a * b}[op]


class _Evaluator:
    """Evaluate one expression against fed series, each (name, labels, value).

    With shape=True no comparison or set operator drops anything and every
    selector returns one series carrying the metric's usual labels, so the
    result names the labels a firing series of the rule would carry.
    """

    def __init__(
        self,
        series: list[tuple[str, dict[str, str], float]],
        now: float,
        shape: bool,
        usual_labels: dict[str, set[str]],
    ) -> None:
        self.series = series
        self.now = now
        self.shape = shape
        self.usual_labels = usual_labels

    def run(self, expr: str) -> Vector | float:
        self.toks, self.i = _tokens(expr), 0
        result = self.expr(0)
        if self.i != len(self.toks):
            raise ValueError(f"unread input at {self.toks[self.i :]}")
        return result

    def peek(self) -> str | None:
        return self.toks[self.i] if self.i < len(self.toks) else None

    def take(self, expected: str | None = None) -> str:
        tok = self.toks[self.i]
        if expected is not None and tok != expected:
            raise ValueError(f"expected {expected!r}, got {tok!r}")
        self.i += 1
        return tok

    def label_list(self) -> list[str]:
        self.take("(")
        names = []
        while self.peek() != ")":
            names.append(self.take())
            if self.peek() == ",":
                self.take(",")
        self.take(")")
        return names

    def expr(self, min_prec: int) -> Vector | float:
        left = self.unary()
        while (op := self.peek()) in _PRECEDENCE and _PRECEDENCE[op] > min_prec:
            self.take()
            is_bool = self.peek() == "bool"
            if is_bool:
                self.take()
            matching: tuple[str, list[str]] | None = None
            if self.peek() in ("on", "ignoring"):
                kind = self.take()
                matching = (kind, self.label_list())
            right = self.expr(_PRECEDENCE[op])
            left = self.binary(op, left, right, is_bool, matching)
        return left

    def unary(self) -> Vector | float:
        tok = self.peek()
        if tok == "-":
            self.take()
            value = self.unary()
            if isinstance(value, float):
                return -value
            return [(_without_name(lb), -v) for lb, v in value]
        if tok == "(":
            self.take("(")
            value = self.expr(0)
            self.take(")")
            return value
        if tok is not None and re.fullmatch(r"\d.*", tok):
            return float(self.take())
        name = self.take()
        if name in _AGGREGATIONS:
            return self.aggregation(name)
        if self.peek() == "(":
            return self.function(name)
        return self.selector(name)

    def matchers(self) -> list[tuple[str, str, str]]:
        out: list[tuple[str, str, str]] = []
        if self.peek() != "{":
            return out
        self.take("{")
        while self.peek() != "}":
            label, op, value = self.take(), self.take(), self.take()
            out.append((label, op, json.loads(value)))
            if self.peek() == ",":
                self.take(",")
        self.take("}")
        return out

    def skip_range(self) -> None:
        if self.peek() == "[":
            while self.take() != "]":
                pass

    def selector(self, name: str) -> Vector:
        matchers = self.matchers()
        self.skip_range()
        fed_as = name
        if self.peek() == "offset":
            self.take("offset")
            fed_as = f"{name} offset {self.take()}{self.take()}"
        if self.shape:
            labels = {label: "x" for label in self.usual_labels.get(name, {"instance", "job"})}
            labels.update({lb: v for lb, op, v in matchers if op == "="})
            labels["__name__"] = name
            return [(frozenset(labels.items()), 1.0)]
        out = []
        for series_name, labels, value in self.series:
            if series_name != fed_as:
                continue
            ok = True
            for label, op, want in matchers:
                have = labels.get(label, "")
                hit = re.fullmatch(want, have) is not None if op in ("=~", "!~") else have == want
                ok &= hit if op in ("=", "=~") else not hit
            if ok:
                out.append((frozenset({**labels, "__name__": name}.items()), value))
        return out

    def function(self, name: str) -> Vector | float:
        self.take("(")
        if name in ("absent", "absent_over_time"):
            metric = self.take()
            matchers = self.matchers()
            self.skip_range()
            self.take(")")
            labels = frozenset((lb, v) for lb, op, v in matchers if op == "=")
            if self.shape:
                return [(labels, 1.0)]
            return [] if self.selector_from(metric, matchers) else [(labels, 1.0)]
        args: list[Vector | float] = []
        while self.peek() != ")":
            args.append(self.expr(0))
            if self.peek() == ",":
                self.take(",")
        self.take(")")
        if name == "time":
            return self.now
        if name == "vector":
            assert isinstance(args[0], float)
            return [(frozenset(), args[0])]
        if name == "clamp_min":
            vec, floor = args
            assert isinstance(vec, list) and isinstance(floor, float)
            return [(_without_name(lb), max(v, floor)) for lb, v in vec]
        if name in _RANGE_FUNCTIONS:
            [vec] = args
            assert isinstance(vec, list)
            return [(_without_name(lb), v) for lb, v in vec]
        raise ValueError(f"unknown function {name}")

    def selector_from(self, name: str, matchers: list[tuple[str, str, str]]) -> Vector:
        saved = self.toks, self.i
        text = name + "{" + ",".join(f"{lb}{op}{json.dumps(v)}" for lb, op, v in matchers) + "}"
        self.toks, self.i = _tokens(text), 1
        try:
            return self.selector(name)
        finally:
            self.toks, self.i = saved

    def aggregation(self, name: str) -> Vector:
        by: list[str] | None = None
        if self.peek() == "by":
            self.take()
            by = self.label_list()
        self.take("(")
        vec = self.expr(0)
        self.take(")")
        if self.peek() == "by":
            self.take()
            by = self.label_list()
        assert isinstance(vec, list)
        groups: dict[Labels, list[float]] = {}
        for labels, value in vec:
            key = frozenset((k, v) for k, v in labels if by is not None and k in by)
            groups.setdefault(key, []).append(value)
        folds: dict[str, Callable[[list[float]], float]] = {
            "sum": sum,
            "min": min,
            "max": max,
            "avg": lambda vs: sum(vs) / len(vs),
            "count": lambda vs: float(len(vs)),
        }
        return [(key, float(folds[name](values))) for key, values in groups.items()]

    def binary(
        self,
        op: str,
        left: Vector | float,
        right: Vector | float,
        is_bool: bool,
        matching: tuple[str, list[str]] | None,
    ) -> Vector | float:
        comparison = _PRECEDENCE[op] == 3
        if op in ("and", "or", "unless"):
            assert isinstance(left, list) and isinstance(right, list)
            return self.set_op(op, left, right, matching)
        if isinstance(left, float) and isinstance(right, float):
            if comparison:
                return float(_compare(op, left, right))
            return _arith(op, left, right)
        if isinstance(left, float) or isinstance(right, float):
            out = []
            vec = right if isinstance(left, float) else left
            assert isinstance(vec, list)
            for labels, value in vec:
                a, b = (left, value) if isinstance(left, float) else (value, right)
                assert isinstance(a, float) and isinstance(b, float)
                if not comparison:
                    out.append((_without_name(labels), _arith(op, a, b)))
                elif is_bool:
                    out.append((_without_name(labels), float(_compare(op, a, b))))
                elif _compare(op, a, b) or self.shape:
                    out.append((labels, value))
            return out
        rights = {self.signature(lb, matching): (lb, v) for lb, v in right}
        out = []
        for labels, value in left:
            hit = rights.get(self.signature(labels, matching))
            if hit is None:
                continue
            other = hit[1]
            result_labels = self.result_labels(labels, matching)
            if not comparison:
                out.append((result_labels, _arith(op, value, other)))
            elif is_bool:
                out.append((result_labels, float(_compare(op, value, other))))
            elif _compare(op, value, other) or self.shape:
                out.append((labels, value))
        return out

    @staticmethod
    def signature(labels: Labels, matching: tuple[str, list[str]] | None) -> Labels:
        plain = _without_name(labels)
        if matching is None:
            return plain
        kind, names = matching
        if kind == "on":
            return frozenset((k, v) for k, v in plain if k in names)
        return frozenset((k, v) for k, v in plain if k not in names)

    @staticmethod
    def result_labels(labels: Labels, matching: tuple[str, list[str]] | None) -> Labels:
        plain = _without_name(labels)
        if matching is not None and matching[0] == "on":
            return frozenset((k, v) for k, v in plain if k in matching[1])
        if matching is not None:
            return frozenset((k, v) for k, v in plain if k not in matching[1])
        return plain

    def set_op(
        self, op: str, left: Vector, right: Vector, matching: tuple[str, list[str]] | None
    ) -> Vector:
        if self.shape:
            return left + right if op == "or" else left
        right_sigs = {self.signature(lb, matching) for lb, _ in right}
        if op == "and":
            return [(lb, v) for lb, v in left if self.signature(lb, matching) in right_sigs]
        if op == "unless":
            return [(lb, v) for lb, v in left if self.signature(lb, matching) not in right_sigs]
        left_sigs = {self.signature(lb, matching) for lb, _ in left}
        return left + [(lb, v) for lb, v in right if self.signature(lb, matching) not in left_sigs]


def evaluate(
    expr: str, series: list[tuple[str, dict[str, str], float]], now: float = 0.0
) -> Vector | float:
    """The instant result of `expr` over fed series, each (name, labels, value)."""
    return _Evaluator(series, now, shape=False, usual_labels={}).run(expr)


def firing_labels(expr: str, usual_labels: dict[str, set[str]]) -> list[set[str]]:
    """The label names each series a firing `expr` returns would carry.

    `usual_labels` names the labels each metric carries; a metric not in it
    carries instance and job.
    """
    result = _Evaluator([], 0.0, shape=True, usual_labels=usual_labels).run(expr)
    assert isinstance(result, list), f"{expr} returns a scalar"
    return [{k for k, _ in labels if k != "__name__"} for labels, _ in result]
