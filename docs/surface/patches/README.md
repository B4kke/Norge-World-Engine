# Scale-correction patches

Text patches for bindings SURFACE does not own. The provider patch is the
recommended tile size; see [contract-v2.md](../contract-v2.md) and the generated
`nwe.surface.scale-correction-contract/1`.

| Patch | Owner | Contents |
|---|---|---|
| `lumen-material-scale.patch` | LUMEN | `roofLines.mjs` UV divisor 2.4 to 8.0; `landmarks.mjs` brick repeat 4/3 to 1; `architecture.mjs` school brick UV multiplier 2.38 to 4/3 |
| `model-embedded-material-scale.patch` | model owner | `build_smedstuvegen_housing.py` bake scales 2.2 to 8.0 and 1.1 to 1.57 |

Both apply cleanly to the branch head when written:

```sh
git apply --check docs/surface/patches/lumen-material-scale.patch
git apply --check docs/surface/patches/model-embedded-material-scale.patch
```

Do not apply them from SURFACE. LUMEN reviews and applies the renderer patch;
the model owner regenerates and validates the GLBs before replacing any model.
SURFACE has applied only the material-library catalog sizes it owns
(`building_walls` 1.57 m, `building_roofs` 8.0 m in `manifest.json`).
