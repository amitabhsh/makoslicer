# Working on MakoSlicer

MakoSlicer is a 3D-printing slicer written in Blood (`anomalyco/blood`, pinned to 0.0.26).

## Rules

1. **Clean room.** Never open, fetch, search for or quote the source code of OrcaSlicer, BambuStudio,
   PrusaSlicer, Slic3r, SuperSlicer, Cura/CuraEngine, Kiri:Moto or bloodletter. Published papers,
   user documentation and general knowledge of algorithms are fine. Write everything yourself.
2. **Respect the packages.** Each folder is one package with one job; `docs/ARCHITECTURE.md` says which.
   Change the shared types (`geom/types.blood`, `model/types.blood`, `conf/settings.blood`,
   `path/types.blood`) only when there is no other way.
3. **Check with your own eyes too.** After changing how lines are made, run `tools/check_gcode.py` with
   `--every-layer` on a real model, and look at the layers in the preview.
4. **Honest reports.** Say what is done, what is partial and what is missing. Never weaken, skip or
   delete a test to make it pass, and never report a number that you did not measure.

## Blood in five minutes

```sh
export PATH=$HOME/.blood/bin:$PATH
blood check PKG          # types
blood test PKG           # tests; add --release for speed
blood bench -k NAME      # pub fn bench_*(mut b: std.perf.Bencher) -> u64
blood map --sig 'geom.*' # signatures
```

- Read `~/.blood/default/share/skill/SKILL.md` first, then `references/language.md` and
  `references/traps.md` beside it. `geom/*.blood` is good example code. `std` signatures are in
  `~/.blood/default/share/skill/std.sig` (grep it; don't read it whole).
- `let x = 0` is mutable. No `let mut`, no semicolons, no `as`, no imports, no `+` on `str`.
- `Vec.get` clones; use `v[i]`. Reuse buffers with `.clear()`. Numbers: `.to_f64()`, `.to_i64()`.
- Closures passed to `sort_by`: `v.sort_by { a, b => a.k.cmp(b.k) }`.
- Hidden items are `priv`. Names are unique across packages, so prefix public ones with the package.
- Integer overflow, bad indexes and failed `requires` trap: never let user input reach them.

## Style

Short functions, a `///` line on every public item that says what it does in plain words, no dead
code, no commented-out code, no TODO. Deterministic: same input, same output, whatever the number of
threads (no unseeded randomness, no iteration over hash order). Test behaviour with real shapes and
measured quantities (areas, lengths, counts), not that a function "runs".
