# Third-party software

| Component | Location | License |
| --- | --- | --- |
| [three.js](https://github.com/mrdoob/three.js) r160 and its example loaders | `vendor/three/` | MIT |
| [fflate](https://github.com/101arrowz/fflate) (used by the FBX loader) | `vendor/three/examples/jsm/libs/` | MIT |
| [occt-import-js](https://github.com/kovacsv/occt-import-js) (Open CASCADE compiled to WebAssembly) | `vendor/occt/` | LGPL-2.1 with the Open CASCADE exception |

These files are included unmodified. To use a different build of any of them, replace the files in
`vendor/` — the app loads them as ordinary ES modules and a WASM file, with no bundling.
