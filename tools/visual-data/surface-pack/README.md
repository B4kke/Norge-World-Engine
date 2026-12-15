# SURFACE: offline texture packaging pilot

Requires Python 3.11+ and Pillow. Uses only already acquired PR #92 registry
variants. For example:

```sh
python3 tools/visual-data/surface-pack/pack.py ~/.cache/nwe92 ambientCG/Asphalt007 /tmp/surface-asphalt --toktx /path/to/toktx
ktx validate --gltf-basisu /tmp/surface-asphalt/diffuse.ktx2
```

The supplied executable should come from [Khronos KTX-Software](https://github.com/KhronosGroup/KTX-Software/releases/tag/v4.4.2); the tested Linux x86_64 archive SHA-256 is
`a8781bad05f9624edbf910b7f258cd0a4ba7d3e63b49ecc0a0ab440bf6a0a245`.
Each source is checked against inventory length and SHA-256. The encoder writes
ETC1S base color (sRGB) and UASTC data maps (linear), with a complete generated mip chain.
The manifest preserves the source page, license and known physical scale; absent
scale stays null. Normal GL convention is retained. There is no implied DX export
or automatic material admission. Use a fresh output directory outside Git.
Failed encodes may leave partial files but do not write a complete manifest.

Without `--toktx`, the tool writes a WebP comparison candidate and a 2×2
base-color tiling sheet. On the two asphalt samples, exact data-map preservation
made the WebP packs larger than existing JPEGs; do not promote them as optimized.
The tiling sheet is not proof of in-engine PBR quality. Channel packing,
normal-aware mip validation, Unreal variants and renderer/VRAM/FPS QA are follow-up work.

## Local material test scene

Serve a fresh, isolated loopback-only directory on port 8173. Link its three
read-only inputs as `three/` (installed Three.js distribution, including Basis
worker files), `source/` (verified Asphalt007-2K bundle) and `packed/` (pilot output
from the command above). Copy `scene.html` in as `index.html` and run
`node /path/to/scene-smoke.cjs` from the served directory (set
`PLAYWRIGHT_ENTRY` to the installed module if it is not on Node's search path).
The smoke test blocks external HTTP requests and saves both same-camera screenshots.

Test result: 5/5 KTX2 files accepted by Khronos glTF validation and decoded
by Three.js KTX2Loader; 11 mip levels each, 6,990,640 bytes total compressed
GPU upload payload. WebGL2 Vulkan/ANGLE on RTX 2080 Super verified in KTX2 run.
The payload is not real process VRAM. Two local 1000×620 views, 20,000 triangles
each; P50/P95 time around render+gl.finish measured over 60 samples after 5 warmups:
JPEG 0/0.50 ms, KTX2 0.20/0.30 ms; timer granularity and missing GPU identity on
the JPEG run prohibit a performance comparison. Source JPEG maps totaled 2,431,139
bytes; generated KTX2 maps 4,265,133 bytes including full mips, so this is not a
transfer-size optimization. Base-color decoded PSNR: 35.79 dB.

## Unreal import pilot (separate original-resolution export)

```sh
python3 tools/visual-data/surface-pack/unreal_pack.py ~/.cache/nwe92 ambientCG/Asphalt007 /tmp/surface-unreal-asphalt
```

The command verifies publisher-derived local hashes, file size, format and
pixel dimensions against the registry before copying original JPEGs unchanged.
Import settings and hashes are declared in `unreal-import.json`: sRGB base
color, linear DirectX normal (no green flip) and linear R-channel material maps.
No Metal/Opacity channels are manufactured. This is an import-input package,
not a native Unreal asset; editor import, cooking and runtime are not verified.
