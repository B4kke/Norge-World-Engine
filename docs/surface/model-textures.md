# SURFACE: model-embedded and model-referenced textures

The standalone scanner inspects local glTF 2.0 and GLB packages. It emits only
metadata into a new **local** JSON file; do not commit model-level reports.
Python and Pillow (PNG, JPEG and WebP support) are required. KTX2 dimensions
are read from the header without decoding the compressed texture.

```sh
python3 tools/visual-data/surface_model_textures.py \
  --models /path/to/local/export --output /tmp/model-texture-audit.json
python3 -m unittest discover -s tools/visual-data -p test_surface_model_textures.py
```

The scanner follows glTF material texture references to image sources, including
declared texture-extension alternatives. It hashes the exact compressed image
payload, records storage class, dimensions, format and expected use (map roles,
channels and color space). It does not dereference network URLs or paths outside
the model's directory. Malformed entries are reported as errors rather than
included as valid texture observations. Multiple slots can legally reference the
same payload, so count unique hashes for content identity and image entries for
coverage. Neither number measures renderer memory.

## Verified local snapshots

| Snapshot | Models | Models with images | Image entries | Unique exact image hashes | Source image bytes | Dimension range |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Verified NWE web-build GLBs | 100 | 58 | 408 | 160 | 56,014,413 | 64–4096 px per axis, observed min/max |
| Local PR #92 glTF source directory | 16 | 16 | 72 | 70 | 44,801,711 | 1024 px |
| Local PR #92 generated props directory | 44 | 44 | 204 | 72 | 142,114,662 | 1024 px |

Zero scan failures. The 408 web image entries and 204 generated-prop entries
were read from GLB buffer views; the 72 glTF source entries came from referenced
local files. Formats were JPEG/PNG/WebP for web and JPEG/PNG for prop exports.
The directories overlap in asset lineage; do not add the unique counts or treat
each generated LOD as a distinct downloaded model pack. Models without image
entries may use solid materials, vertex colors, or external engine assets not
represented in glTF; the scanner does not conclude that they appear untextured.

In the web build, 37 image entries are referenced by both sRGB and linear
material slots. This is a QA lead, not confirmed faulty content: the importer may
create distinct GPU texture views or the reuse may be intentional. Verify
bindings and measured visual behavior before relabeling or deduplicating those
textures. These expected color spaces come from material slot semantics, not an
ICC-profile or GPU-state audit. Dimensions and MIME are inspected from the file
headers, not a full image decode. No license, physical UV scale, seamlessness,
source receipt, near-duplicate similarity, GPU memory or runtime role validation
is inferred from this scan. The source Asset Library and its receipts retain
responsibility for provenance. No assets, generated images, or per-model
metadata are shipped with this report.

The Nannestad runtime subset, including study GLB digests, same-image
base/normal pairs and measured texel density, is recorded in
[nannestad-materials.md](nannestad-materials.md).
