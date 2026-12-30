# Credits and third-party notices

What MakoSlicer builds on, and whom to credit. Checked on 29 December 2026. This is a record of what was found, not legal advice.

For MakoSlicer's own license, see [LICENSE](../LICENSE) at the top of the repository.

## If you give away compiled programs

A compiled `makoslicer` contains parts of the [Blood](https://github.com/anomalyco/blood) standard library and runtime, so some notices have to travel with it. The simplest way is to ship these four files beside the program:

1. MakoSlicer's [LICENSE](../LICENSE)
2. Blood's [LICENSE](https://github.com/anomalyco/blood/blob/v0.0.26/LICENSE)
3. Blood's [THIRD-PARTY-NOTICES.md](https://github.com/anomalyco/blood/blob/v0.0.26/THIRD-PARTY-NOTICES.md)
4. Blood's [UNICODE-LICENSE.txt](https://github.com/anomalyco/blood/blob/v0.0.26/UNICODE-LICENSE.txt)

A Blood installation has copies of the last three in `~/.blood/default/`. Shipping them whole also lists some works that are not in the program.

### What is in the program

This is based on the function names and source paths in a Linux x86-64 release build made with Blood 0.0.26. A macOS build was not inspected.

| Work | Why it is in MakoSlicer | License | Include its notice? |
|---|---|---|---|
| Blood standard library and runtime, © 2026 Anomaly | every program uses them | [MIT](https://github.com/anomalyco/blood/blob/v0.0.26/LICENSE) | Yes |
| [Unicode](https://www.unicode.org/license.txt) character data, © Unicode, Inc. | `std/unicode.blood`, used by text handling | [Unicode License V3](https://github.com/anomalyco/blood/blob/v0.0.26/UNICODE-LICENSE.txt) | Yes |
| [FDLIBM](https://www.netlib.org/fdlibm/), Sun Microsystems | `atan`, `atan2`, `asin`, `acos`, `tan` | [permissive, notice must be kept](https://github.com/anomalyco/blood/blob/v0.0.26/THIRD-PARTY-NOTICES.md) | Yes |
| [Żmij](https://github.com/vitaut/zmij), © Victor Zverovich | writing decimal numbers as text | [MIT](https://github.com/vitaut/zmij/blob/main/LICENSE) | Yes |
| [Dragonbox](https://github.com/jk-jeon/dragonbox), © Junekey Jeon | a part of the same number writing | [Apache 2.0 with LLVM exceptions](https://github.com/jk-jeon/dragonbox/blob/master/LICENSE-Apache2-LLVM) | Recommended. The [LLVM exception](https://llvm.org/LICENSE.txt) lifts the notice conditions for code that compiling embeds |

### In Blood's notices but not found in the program

| Work | Why not |
|---|---|
| Zstandard, libdeflate | They are in Blood's compressor. MakoSlicer reads compressed 3MF files but writes them uncompressed, and the compressor's functions named in the notices are not in the build. |
| musl | The notice covers WebAssembly maths. MakoSlicer is built for native targets. |
| notcurses, Ghostty, Brotli, image-rs, tree-sitter-javascript, jsdiff, OpenCode, OpenTUI, wayland-protocols, wlr-protocols | They are in Blood packages (`pkg/`) that MakoSlicer does not use. |
| Wycheproof, 1BRC, Zoekt | Test and benchmark data of Blood itself. |

On Linux the system's C and maths libraries are linked at run time and are not copied into the program.

## Code and data in this repository

No copied third-party code, fonts, icons or models were found in the repository, and no third-party copyright notices.

- The browser interface in [`app/web`](../app/web) uses the fonts already on your computer and loads no outside library.
- The test models are built by the project's own code, [`tools/make_models.py`](../tools/make_models.py).
- The test and benchmark scripts use tools that you install yourself, such as [NumPy](https://numpy.org/) and, for the browser tests, [Playwright](https://playwright.dev/). They are not copied here.

## Benchmark models

[`bench/fetch_models.py`](../bench/fetch_models.py) downloads these. They are **not** part of this repository, and MakoSlicer's license does not apply to them. The script turns and scales some of the scans.

| Model | Source | Terms | Credit |
|---|---|---|---|
| 3DBenchy | [CreativeTools/3DBenchy](https://github.com/CreativeTools/3DBenchy) | [CC0 (public domain) since 9 April 2025](https://www.3dbenchy.com/license/). No license file was found in the download repository itself. | Not required. Suggested: "#3DBenchy by Daniel Norée and Paulo Kiefe, 3dbenchy.com" |
| Four Voron 2.4 parts | [VoronDesign/Voron-2](https://github.com/VoronDesign/Voron-2/tree/Voron2.4) | [GPL-3.0](https://github.com/VoronDesign/Voron-2/blob/Voron2.4/LICENSE). If you pass the files on, follow that license. | Voron Design |
| Armadillo | [Stanford 3D Scanning Repository](https://graphics.stanford.edu/data/3Dscanrep/), via [common-3d-test-models](https://github.com/alecjacobson/common-3d-test-models) | [Stanford's terms](https://graphics.stanford.edu/data/3Dscanrep/), see below | Stanford Computer Graphics Laboratory |
| Dragon (`xyzrgb_dragon`) | as above | as above | XYZ RGB Inc. and the Stanford Computer Graphics Laboratory |
| Lucy | as above | as above | Stanford Computer Graphics Laboratory |
| Nefertiti | [common-3d-test-models](https://github.com/alecjacobson/common-3d-test-models), which names the Berlin Egyptian Museum and [Thingiverse 3974391](https://www.thingiverse.com/thing:3974391) | Reported as [CC BY-NC-SA 3.0](https://michaelweinberg.org/blog/2019/11/13/nefertiti-scan-nc-license/): no commercial use, share changes alike | Staatliche Museen zu Berlin |

**Stanford's terms, in short** ([full text](https://graphics.stanford.edu/data/3Dscanrep/)):

- Name the source. Research use and free redistribution are welcome.
- Commercial use of the models or of pictures of them needs Stanford's permission, apart from scholarly journals and books.
- Stanford asks that the dragon and Lucy be treated with respect, as they have cultural or religious meaning: no morphing, Boolean operations or simulated damage. The armadillo is free of these limits on handling.

**Unclear points:**

- Whether quoting slicing times measured on these scans in a commercial setting counts as commercial use is not stated. Ask Stanford, or leave the scans out.
- The Thingiverse page for Nefertiti could not be opened, so its license comes from the article linked above. That article also doubts that the restriction can be enforced. Treat the model as non-commercial unless a lawyer says otherwise.

## OrcaSlicer

[OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer) is licensed under the [GNU AGPL-3.0](https://github.com/OrcaSlicer/OrcaSlicer/blob/main/LICENSE.txt). MakoSlicer uses it in these ways:

| Use | Details |
|---|---|
| Benchmark opponent | The released 2.5.5 program, run unmodified ([benchmarks](BENCHMARK.md)). It is not part of this repository. |
| Feature list | Made from its [user documentation](https://github.com/OrcaSlicer/OrcaSlicer/wiki) and release notes: [feature comparison](PARITY.md), [`orca-features.tsv`](orca-features.tsv), with a link per feature. |
| Benchmark settings | Its own printer, process and filament profiles, given to both programs. No copy of those profile files is in this repository. The [test profiles](../conf/orca_compat_tests.blood) are described there as written by hand. |
| Compatibility | MakoSlicer uses the same setting names and placeholders, so that existing profiles and G-code templates can be read. |

The project states that it is a [clean-room project](../AGENTS.md), written without looking at another slicer's source code.

**Names and trademarks.** OrcaSlicer, Voron and other product names belong to their owners. They are used here only to say what MakoSlicer is compared and compatible with. MakoSlicer is not affiliated with or endorsed by any of them.

## Published methods

Algorithms were written for this project. Naming a paper does not mean that its authors endorse MakoSlicer.

### Named in the code

| In MakoSlicer | The idea comes from |
|---|---|
| Variable-width walls ([`walls/arachne.blood`](../walls/arachne.blood)) | T. Kuipers, E. L. Doubrovski, J. Wu, C. C. L. Wang, "A framework for adaptive width control of dense contour-parallel toolpaths in fused deposition modeling", *Computer-Aided Design*, 2020. [doi](https://doi.org/10.1016/j.cad.2020.102907), [arXiv](https://arxiv.org/abs/2004.13497) |
| Shrinking ball, in the same file | J. Ma, S. W. Bae, S. Choi, "3D medial axis point approximation using nearest neighbors and the normal field", *The Visual Computer* 28, 7–19 (online 2011). [doi](https://doi.org/10.1007/s00371-011-0594-7) |
| Lines along thin areas ([`walls/axis.blood`](../walls/axis.blood)) | The chordal axis transform: L. Prasad, "Morphological analysis of shapes", *CNLS Newsletter* 139, Los Alamos, 1997 ([cited here](https://doi.org/10.1007/978-3-540-31965-8_25)) |
| Thinning out points ([`geom/clip.blood`](../geom/clip.blood)) | D. H. Douglas, T. K. Peucker, "Algorithms for the reduction of the number of points required to represent a digitized line or its caricature", *Cartographica* 10, 1973. [doi](https://doi.org/10.3138/FM57-6770-U75U-7727) |
| Fill order of straight lines ([`infill/cells.blood`](../infill/cells.blood)) | Boustrophedon decomposition: H. Choset, P. Pignon, "Coverage path planning: the boustrophedon cellular decomposition", 1998. [doi](https://doi.org/10.1007/978-1-4471-1273-0_32) |
| Hilbert curve infill ([`infill/curves.blood`](../infill/curves.blood)) | D. Hilbert, on a continuous mapping of a line onto a surface, *Mathematische Annalen* 38, 1891. [doi](https://doi.org/10.1007/BF01199431) |
| Gyroid infill ([`infill/tpms.blood`](../infill/tpms.blood)) | A. H. Schoen, "Infinite periodic minimal surfaces without self-intersections", [NASA TN D-5541](https://ntrs.nasa.gov/citations/19700020472), 1970 |
| Fischer-Koch S infill ([`infill/contour.blood`](../infill/contour.blood)) | W. Fischer, E. Koch, "On 3-periodic minimal surfaces", *Zeitschrift für Kristallographie* 179, 31–52, 1987. [doi](https://doi.org/10.1524/zkri.1987.179.14.31) |
| Mixing numbers for fuzzy skin and seams ([`walls/fuzzy.blood`](../walls/fuzzy.blood), [`gcode/seam.blood`](../gcode/seam.blood)) | SplitMix64: G. L. Steele, D. Lea, C. H. Flood, "Fast splittable pseudorandom number generators", OOPSLA 2014. [doi](https://doi.org/10.1145/2660193.2660195) |

The Schwarz diamond surface, also used for infill, is named after H. A. Schwarz.

### Related work

The code does not name these papers. They describe ideas close to what MakoSlicer does.

| In MakoSlicer | Related paper |
|---|---|
| Lightning infill | T. Tricard, F. Claux, S. Lefebvre, "Ribbed support vaults for 3D printing of hollowed objects", *Computer Graphics Forum*, 2019. [doi](https://doi.org/10.1111/cgf.13750) |
| Tree supports | J. Vanek, J. A. G. Galicia, B. Benes, "Clever Support: efficient support structure generation for digital fabrication", *Computer Graphics Forum*, 2014. [doi](https://doi.org/10.1111/cgf.12437) |
| Tree supports | R. Schmidt, N. Umetani, "Branching support structures for 3D printing", ACM SIGGRAPH Studio, 2014. [doi](https://doi.org/10.1145/2619195.2656293) |
| Telling inside from outside by winding numbers | K. Hormann, A. Agathos, "The point in polygon problem for arbitrary polygons", *Computational Geometry*, 2001. [doi](https://doi.org/10.1016/S0925-7721%2801%2900012-8) |

## How it was made

MakoSlicer was written with AI assistance (Claude).
