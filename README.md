<h1 align="center">Holoscope</h1>

<p align="center">
  A holographic 3D model and assembly viewer. Explode any model into its parts, inspect each one,<br>
  focus it, open it into sub-parts, and read a full engineering data sheet — all in the browser.
</p>

<p align="center">
  <img src="docs/overview.jpg" alt="Holoscope showing the AETHER-X7 drone as a holographic assembly" width="720">
</p>

Holoscope is a **viewer, not an editor**. Surfaces render as translucent holograms with edge lines and a
scan sweep, and the interaction model is built around taking things apart and putting them back together.
It runs entirely client-side: no build step, no backend, no account.

## Quick start

```bash
git clone https://github.com/markknoffler/holoscope.git
cd holoscope
npm run dev
```

`npm run dev` starts a zero-dependency static server (Node 18+, nothing to install) and prints a
**Local** and a **Network** URL. Any static file server works too (`python3 -m http.server`, `npx serve`, …),
but ES modules and WebAssembly need `http://`, so opening `index.html` straight from disk will not work.

**On a tablet or phone** — open the **Network** URL that `npm run dev` prints, from a device on the same
Wi-Fi. If it will not load, the Wi-Fi may isolate clients from each other (common on guest, hotel and campus
networks), or your OS firewall is blocking the port.

## Interaction

| Gesture | What happens |
| --- | --- |
| **Hold 3 s** on the model | It opens up. Parts drift apart along the direction they were fitted; the overall shape is kept. Hold again to close. |
| **Click** a part | It lights up, the rest dims, and a callout with a leader line shows its key data. |
| **Double-click** a part | Focus. Every other part flies out of frame along its own axis and the data sheet opens on the right. |
| **Hold 3 s** on a focused part | The part opens into its own sub-parts. Repeat as deep as the model goes. |
| **Drag** | Free rotation at any angle, in any state. Touch works the same way. |
| **Wheel / pinch** · **right-drag** | Zoom · pan. |
| **`]`** or the arrow on the data sheet | Collapse / expand the data sheet. |
| **Triple-click** (or `Esc`) | Step back one level. The scene plays in reverse: parts return and re-assemble. |

<p align="center">
  <img src="docs/callout.jpg" alt="Callout card with leader line on a selected part" width="49%">
  <img src="docs/data-sheet.jpg" alt="Tabbed data sheet for a focused FPGA board" width="49%">
</p>

## The data sheet

Focusing a part opens a tabbed sheet: key readouts (supply, power, mass, size), then
**Overview**, **Electrical** or **Mechanical**, **Software** (a layered stack view), **Sourcing**, and
**Parts** (drill into children). Electronic parts get supply/current/power, ESD, MTBF and MSL;
mechanical parts get material, process, tolerance and finish.

Data comes from the model itself when it has it (see [Embedding data](#embedding-data-from-blender)).
Anything missing is derived deterministically from the part name and geometry, so every imported model
still gets a complete sheet. **All values shown for the bundled models are fictional showcase data.**

## Bundled models

Twelve models are included under [`models/`](models). The flagship is **AETHER-X7**, a fictional survey
quadrotor with ~530 parts: four motor pods with ESC boards, a flight controller, an FPGA vision board, a
companion SBC, a battery pack and BMS, a power distribution board, a gimbal camera, a 32-channel lidar,
a thermal camera, a GNSS mast and a radio module — down to individual MOSFETs, resistors, capacitors and
connectors. Each major assembly is also exported as a standalone model.

## Importing your own models

Drop files onto the page or use **Import model** in the library rail.

| Format | Notes |
| --- | --- |
| `.glb` `.gltf` | Node tree becomes the part hierarchy. Best fidelity; carries custom data. |
| `.obj` `.stl` `.ply` `.fbx` `.dae` | Split into parts by object/group name, or by disconnected solids when the file is a single mesh. |
| `.step` `.stp` `.iges` `.igs` `.brep` | CAD assemblies, tessellated in the browser with OpenCascade (WASM) and keeping the product tree. |

### Embedding data from Blender

Add custom properties to an object, then export glTF with **Include → Custom Properties** enabled:

| Property | Meaning |
| --- | --- |
| `label` | Display name. Objects with a `label` become logical parts. |
| `kind` | `mech`, `electronic` or `sensor` |
| `desc` | One-paragraph description |
| `specs` | JSON object of name → value, shown under Specifications |
| `sw` | Firmware / software stack |
| `mfr`, `pn` | Manufacturer and part number |

Empties become assemblies; meshes become parts. The scripts that generated the demo drone are in
[`blender/`](blender) and show the pattern end to end (run them inside Blender 4/5 in order:
`hl.py` helpers, then `s1`–`s4`).

## Project layout

```
index.html          page shell
css/                style.css (base), hud.css (library rail, callout, data sheet)
js/app.js           scene, part tree, interaction, HUD
js/holo.js          hologram shader materials and edge lines
js/importers.js     format loaders, solid splitting, OpenCascade bridge
js/enrich.js        derives data-sheet fields for parts
models/             bundled GLB models
blender/            Blender scripts that built the demo drone
vendor/             three.js r160 and occt-import-js (vendored, no CDN)
```

## Browser support

Any current browser with WebGL 2 and WebAssembly: Safari (including iPadOS), Chrome, Edge, Firefox.
Large models are drawn as one hologram pass per mesh, so very heavy CAD assemblies are slower on
tablets than on a desktop GPU.

## Credits and licenses

Holoscope is released under the [MIT License](LICENSE). Bundled third-party code is listed in
[NOTICE.md](NOTICE.md): [three.js](https://threejs.org) (MIT) and
[occt-import-js](https://github.com/kovacsv/occt-import-js) (LGPL-2.1, built on Open CASCADE).
The demo drone and every manufacturer, part number and price in it are invented.
