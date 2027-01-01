"""Two-way tolerance checks for continuous 3D polylines, using rational arithmetic."""
# Copyright 2027 Span Envelope contributors. Apache-2.0.
from __future__ import annotations

import argparse
import json
import math
import sys
from bisect import bisect_left, bisect_right
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path

Q = Fraction
Point = tuple[Q, Q, Q]


def _number(x) -> Q:
    if isinstance(x, bool) or not isinstance(x, (int, float, Decimal, Q)):
        raise ValueError("Expected a finite numeric value")
    if isinstance(x, float):
        if not math.isfinite(x):
            raise ValueError("Nonfinite coordinate or tolerance")
        x = Decimal(str(x))
    if isinstance(x, Decimal):
        if not x.is_finite() or abs(x.adjusted()) > 75 or len(x.as_tuple().digits) > 75:
            raise ValueError("Decimal outside supported precision or range")
    r = Q(x)
    if max(r.numerator.bit_length(), r.denominator.bit_length()) > 256:
        raise ValueError("Rational coordinate or tolerance exceeds 256 bits")
    return r


def _curve(values) -> list[Point]:
    if not isinstance(values, (tuple, list)) or not values:
        raise ValueError("Each path must be a nonempty array of 3D points")
    points = []
    for p in values:
        if not isinstance(p, (tuple, list)) or len(p) != 3:
            raise ValueError("Each point must have three coordinates")
        points.append((_number(p[0]), _number(p[1]), _number(p[2])))
    if len(points) == 1:
        points.append(points[0])
    return points


def _sub(a: Point, b: Point) -> Point:
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def _dot(u: Point, v: Point) -> Q:
    return u[0] * v[0] + u[1] * v[1] + u[2] * v[2]


def _at(a: Point, delta: Point, t: Q) -> Point:
    return a[0] + t * delta[0], a[1] + t * delta[1], a[2] + t * delta[2]


def _distance2(p: Point, start: Point, vec: Point, norm2: Q) -> Q:
    rel = _sub(p, start)
    projection = _dot(rel, vec)
    if not norm2 or projection <= 0:
        return _dot(rel, rel)
    if projection >= norm2:
        end_rel = _sub(rel, vec)
        return _dot(end_rel, end_rel)
    return _dot(rel, rel) - projection * projection / norm2


def _directed(source: list[Point], target: list[Point], tol2: Q,
              max_depth: int, max_checks: int, explain: bool) -> dict:
    segments = []
    for p, q in zip(target, target[1:]):
        vec = _sub(q, p)
        segments.append((p, vec, _dot(vec, vec)))
    report = {"status": "within", "checks": 0, "covered_pieces": 0}
    if explain:
        report["cover"] = []

    for index, (a, b) in enumerate(zip(source, source[1:])):
        delta = _sub(b, a)
        span2 = _dot(delta, delta)
        # Split at projected target vertices first. This also handles zero
        # tolerance on coincident lines with unequal vertex partitions.
        cuts = sorted({_dot(_sub(p, a), delta) / span2 for p in target}) if span2 else []
        cache = {}
        stack = [(Q(0), Q(1), 0)]
        while stack:
            lo, hi, depth = stack.pop()
            for t in (lo, hi):
                if t in cache:
                    continue
                if report["checks"] + len(segments) > max_checks:
                    report.update(status="unresolved", reason="check budget")
                    return report
                point = _at(a, delta, t)
                distances = [_distance2(point, *segment) for segment in segments]
                report["checks"] += len(segments)
                fits = {i for i, d in enumerate(distances) if d <= tol2}
                if not fits:
                    nearest = min(range(len(segments)), key=distances.__getitem__)
                    report.update(status="outside", witness={
                        "source_segment": index, "t": str(t),
                        "point": [str(v) for v in point],
                        "nearest_segment": nearest, "distance_squared": str(distances[nearest]),
                    })
                    report.pop("reason", None)
                    return report
                cache[t] = fits

            # A segment thickened by a radius is convex. Both endpoints
            # must fit the SAME target segment before accepting this piece.
            common = cache[lo] & cache[hi]
            if common:
                report["covered_pieces"] += 1
                if explain:
                    report["cover"].append([index, str(lo), str(hi), min(common)])
                continue
            if depth >= max_depth:
                report.update(status="unresolved", reason="depth budget")
                continue
            first = bisect_right(cuts, lo)
            last = bisect_left(cuts, hi)
            mid = cuts[(first + last) // 2] if first < last else (lo + hi) / 2
            stack.extend([(mid, hi, depth + 1), (lo, mid, depth + 1)])
    return report


def compare(a, b, tolerance, *, max_depth=16, max_checks=200000, explain=False) -> dict:
    """Check both directions with an independent per-direction work budget."""
    if type(max_depth) is not int or not 0 <= max_depth <= 64:
        raise ValueError("max_depth must be an integer from 0 to 64")
    if type(max_checks) is not int or max_checks < 0:
        raise ValueError("max_checks must be a nonnegative integer")
    tol = _number(tolerance)
    if tol < 0:
        raise ValueError("Negative tolerance")
    left, right = _curve(a), _curve(b)
    options = (tol * tol, max_depth, max_checks, explain)
    forward = _directed(left, right, *options)
    reverse = _directed(right, left, *options)
    states = {forward["status"], reverse["status"]}
    status = "outside" if "outside" in states else "unresolved" if "unresolved" in states else "within"
    return {"status": status, "tolerance": str(tol), "forward": forward, "reverse": reverse}


def _record(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError("Duplicate JSON field")
        data[key] = value
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", default="-", help="JSON path or - for standard input")
    parser.add_argument("--max-depth", type=int, default=16)
    parser.add_argument("--max-checks", type=int, default=200000)
    parser.add_argument("--explain", action="store_true", help="List covered parameter intervals")
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read() if args.input == "-" else Path(args.input).read_bytes()
        data = json.loads(raw.decode("utf-8-sig"), parse_float=Decimal, object_pairs_hook=_record)
        if not isinstance(data, dict) or data.keys() != {"a", "b", "tolerance"}:
            raise ValueError("Expected exactly a, b and tolerance")
        result = compare(**data, max_depth=args.max_depth, max_checks=args.max_checks,
                         explain=args.explain)
        print(json.dumps(result, indent=2))
        return {"within": 0, "outside": 1, "unresolved": 3}[result["status"]]
    except (ValueError, OSError, InvalidOperation, RecursionError) as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
