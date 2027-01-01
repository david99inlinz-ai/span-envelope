# Span Envelope

Compare two **continuous 3D polylines** against a distance tolerance. Use it
after simplifying, resampling or repairing an edge. An extra vertex on a
straight segment should be harmless. A narrow spike between two samples
can change the result.

This is an offline Python 3.11+ library and CLI with no third-party dependencies.
Every segment in both directions is considered. The result includes a
specific point when the comparison finds a violation.

## Run

```sh
python span_envelope.py split.json --explain
python span_envelope.py spike.json
python span_envelope.py split.json --max-depth 0
python -m unittest test_span_envelope
```

The examples deliberately return different exit codes.

| Status | Exit | Meaning |
| --- | ---: | --- |
| within | 0 | Both paths are covered in both directions, including equality at the threshold |
| outside | 1 | A witness point is farther than the tolerance from the entire other path |
| invalid input | 2 | Read the diagnostic on stderr |
| unresolved | 3 | No violation found, but coverage remains unproved at the chosen budget |

[split.json](split.json) compares a line with the same line divided at its
midpoint. Both directions pass. [spike.json](spike.json) contains a point
at (0.05, 1, 0) above the straight line at y = 0. With tolerance 0.1 the
forward direction fails. Its witness has squared distance 1. The reverse
direction passes. With `--max-depth 0` the differently divided line returns
`unresolved`, so scripts can distinguish lack of proof from a measured violation.

## Input and output

Supply one UTF-8 JSON document by path or stdin. Use the same coordinate frame
and units for both inputs and the tolerance. Each list must have at least one
point. Singletons and repeated vertices are allowed. Close a loop explicitly
by repeating its first point.

```json
{"a":[[0,0,0],[1,0,0]],"b":[[0,0,0],[0.5,0,0],[1,0,0]],"tolerance":0.01}
```

```python
from fractions import Fraction
from span_envelope import compare

result = compare([(0, 0, 0), (3, 0, 0)],
                 [(0, 0, 0), (1, 0, 0), (3, 0, 0)], Fraction(0), explain=True)
assert result["status"] == "within"
print(result["forward"]["cover"])
# [[0, "0", "1/3", 0], [0, "1/3", "1", 1]]
```

`forward` checks A against B. `reverse` checks B against A. Indices start at
zero. A cover row is [source segment, start fraction, end fraction, target
segment]. Witnesses report the source segment, local parameter, coordinates,
nearest target segment and squared distance. Fractions are exact strings
in the output. With an incomplete or failed check a cover may be partial.

## Method and limits

For a source point, compute the squared distance to every target segment by
clamping the perpendicular projection to its endpoints. For a source interval,
accept it only when both endpoints are within tolerance of the **same** target
segment. The closed radius neighborhood of one segment is convex, so that
test covers its entire interior. Otherwise subdivide at projected target
vertices, then at midpoints. A failed point is a witness. A budget stop can
leave an ambiguous transition unresolved.

- The default limits are 16 subdivision levels and 200,000 point-to-segment
  distance checks per direction. Adjust with `--max-depth` (0–64) and
  `--max-checks`. The point budget excludes input parsing and sorting.
  Work grows with the product of the segment counts. Use small edge pairs.
- JSON decimals are read as decimal numbers. Python floats use their shortest
  round-trip decimal spelling. The API also accepts integers, Decimal and
  Fraction. Inputs must be finite, with nonnegative tolerance. Each rational
  numerator and denominator is limited to 256 bits. Decimal values have at
  most 75 significant digits and absolute adjusted exponent 75.
- This is a tolerance decision for the given linear paths. It does not bound
  error between a spline and its discretization, certify a part, compute an
  exact global maximum distance, read STEP files or modify any geometry.

[Isolated upstream comparison and patch](REPLAY.md) · [License](LICENSE) · [Attribution](NOTICE)
