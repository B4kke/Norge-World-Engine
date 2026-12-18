# Experimental PR91 -> PR90 tree integration

This branch retains existing PR89/90 landmark models, traffic, roads and
normal vegetation. No branch merge, deployment or curated asset replacement.
The optional measured-tree plan is produced by the PR91 compiler.

1. In the PR91 compiler environment, set hybrid_asset_fitting=true in the
   actual reconstruction manifest (and use the existing source hashes,
   declared CRS, NN2000 and 0.20 m grid or finer when justified).
2. Run:
   ```sh
   python -m nwe_compiler.reconstruction_cli manifest.json candidate.json --grid-output grids
   python -m nwe_compiler.reconstruction_runtime_plan candidate.json trees.json
   ```
3. In the PR90 checkout, copy trees.json to
   apps/world-viewer/public/nwe-hybrid/trees.json. Use the printed SHA-256.
   Start the existing dev viewer, with its usual staged world, and append
   `?hybrid-trees=<64 lowercase hex SHA-256>&graphics=ultra` to the explore URL
   (or use & if there is already a query). Do not commit or deploy private
   local source products. This is explicitly experimental and opt-in.

The viewer verifies the JSON digest and contract. It matches each anchor
within 1.5 m to a unique existing crown; ambiguous, unmatched or blocked
candidates leave existing vegetation unchanged. Root must be within 1.5 m
of anchor, agree with runtime ground within 0.35 m, and pass known road
pavement, building footprint and existing vegetation exclusion checks.
These checks are against current mapped coverage, not a survey of every
possible obstacle. No new standalone trees are inserted.

The existing verified GLB library (spruce-tree, pine-tree, birch-tree,
oak-tree) is reused through the existing loader. Shape family selection
is heuristic, not botanical identification. Source radial envelope sampled
at 16 normalized heights, continuous shared warp table with 129 nodes.
Root ground and crown reference elevations remain separate. Lower stem
radius is illustrative, not measured DBH. The full-model warp retains
topology, UV, material bindings and texture maps, with adjusted normals.
No independent branch reconstruction. Near-field deformation cache limited
to 10 balanced / 20 high / 32 ultra; remaining instances use approximate
height/width scale and existing distant crown cards. Repeated deformation
is avoided while an individual near model remains selected. These limits
are provisional, not measured GPU budgets.

Diagnostics: app.dataset.hybridTrees reports accepted/blocked/ambiguous/
unmatched counts. Vegetation detail reports hybridDeformed where populated.
Existing building architecture and sign layers are unchanged; no generic
replacement is promoted. Real candidate and before/after screenshot from
same camera are mandatory before production admission.

PR91 is still separate. Actual downloaded local datasets and local GPU are
not available in the chat environment. Synthetic geometry tests do not
prove real scene accuracy, visual appearance or frame rate.
