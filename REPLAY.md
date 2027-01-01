# Comparing the knot-span decision

[Issue #46144](https://github.com/tangency-labs/solidcraft/issues/46144)
reported two incorrect decisions in a CAD kernel. The upstream
[PR #46145](https://github.com/tangency-labs/solidcraft/pull/46145)
is a separate proposal. This repository has no affiliation with the maintainers.

The [pinned code](https://github.com/tangency-labs/solidcraft/blob/f449fcde2c4ec4530a1701a06ad0ee1f0ab98b9c/solidcore/crates/solidcore-kernel/src/heal/curve_cusps.rs#L1461-L1624)
asks for a curve cover over a parameter cell. The
[cover contract](https://github.com/tangency-labs/solidcraft/blob/f449fcde2c4ec4530a1701a06ad0ee1f0ab98b9c/solidcore/crates/solidcore-kernel/src/heal/stitch/bounds.rs)
can yield a box per intersecting knot span, including a span touching the
cell at a single knot. Keeping just the first box can exclude an interior
feature or leave part of a straight line uncovered.

[all-spans.patch](all-spans.patch) folds the coordinate bounds across every
box with the interval hull operation. Empty covers still fail. Wider boxes
can take more work to subdivide. The existing depth and work limits remain
in effect. The Rust predicate returning false can also mean insufficient
evidence for acceptance.

## Measured on the isolated routine

| Directed comparison | Limit | Original | Patched |
| --- | ---: | --- | --- |
| Straight line to identical line split at 0.5 | 0.01 | false | true |
| Line with spike of height 1 at x = 0.05 to straight line | 0.1 | true | false |

The spike is between x = 0.03 and x = 0.06, inside the first of sixteen
initial cells. Controls for identity, separated lines, a negative threshold
and an empty cover pass in both runs.

The replay uses the exact box-distance helpers and directed decision loop from
the pinned Rust file. It supplies a small interval adapter and one box per
overlapping span for synthetic, piecewise linear graphs with parameter x.
The adapter uses floating-point endpoint interpolation. It is a regression
fixture, not a validated general interval arithmetic package. The full kernel,
its own spline evaluation, STEP import and the CAD application were not built
or tested. The independent Python tool checks both directions with rational
arithmetic and reports inconclusive outcomes separately.

## Reproduce offline

Place the pinned source file in an otherwise disposable directory at
`solidcore/crates/solidcore-kernel/src/heal/curve_cusps.rs`. Set `root` to that directory and run these
commands from the Span Envelope checkout. Use Python 3.11+, Git and a working
Rust compiler with f64 next_up/next_down support. No Cargo project is needed.

```sh
set -e
root=/path/to/disposable-tree
patch_file="$PWD/all-spans.patch"
python replay.py "$root"
git -C "$root" -c core.autocrlf=false apply --check "$patch_file"
git -C "$root" -c core.autocrlf=false apply "$patch_file"
trap 'git -C "$root" -c core.autocrlf=false apply --reverse "$patch_file"' EXIT
python replay.py "$root"
```

On the tested Windows setup both replay commands used `--windows-gnu` with
the preinstalled rustup 1.95.0 x86_64-pc-windows-gnu toolchain. The example
above uses the default compiler in a POSIX shell. The harness checks both
input files, writes to a temporary directory under the disposable tree, and
builds only the selected routine and the included adapter.

Pinned upstream commit: `f449fcde2c4ec4530a1701a06ad0ee1f0ab98b9c`.
SHA-256 after normalizing CRLF to LF:

- Original: `b8d950d17706a0f2e4ae788ba3ce011876348311d8bd7838ecec88599e0d4229`
- Patched: `8957581bcc1ed29263a884fea7e795e0bb49aa35a94d5cd447ee9172929ef1f4`

The original hash was verified again after reversing the patch.
See [NOTICE](NOTICE) for solidcore and USD BRep attributions.
