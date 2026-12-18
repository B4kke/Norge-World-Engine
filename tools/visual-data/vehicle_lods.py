"""Run with blender -b --factory-startup -P tools/visual-data/vehicle_lods.py.
Build traffic-distance variants of vinish.dev CC BY 4.0 vehicles in metres.
Full detail and wheel pivots are kept in the original near-field GLBs.
"""
from pathlib import Path
import bpy
import bmesh

directory = Path(__file__).resolve().parents[2] / 'apps/world-viewer/public/assets/fleet'
palette = {
    'Bodywork': ((.32, .35, .39), .32, .28),
    'Glazing': ((.016, .034, .051), .23, .16),
    'Trim': ((.016, .018, .019), .08, .60),
    'Brightwork': ((.42, .45, .46), .64, .28),
    'Tail': ((.66, .015, .009), .18, .22),
    'Lights': ((.91, .89, .76), .2, .21),
}

def classify(name):
    if name.startswith(('Paint_', 'Livery_')):
        return 'Bodywork'
    if name.startswith('Glass'):
        return 'Glazing'
    if name.startswith(('Seat','Steering','Screen','Belt','Grab','Carpet','Strap','Pedal','Floor','Lining','Bolt','Chassis','Nut','Spring','Damper','Tread','Speaker','Headliner','Disc','Caliper','Pad','Wood')):
        return None
    if 'Red' in name:
        return 'Tail'
    if name in ('Plate','LED','Projector','Lens','Reflector','Roof_White'):
        return 'Lights'
    if name.startswith(('Alloy','Rim','Chrome','Steel','Satin','Exhaust')):
        return 'Brightwork'
    return 'Trim'

for source in sorted(directory.glob('*.glb')):
    if source.stem.endswith('-road'):
        continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.make_single_user(object=True, obdata=True)
    bpy.context.view_layer.objects.active=next(o for o in bpy.context.scene.objects if o.type=='MESH')
    bpy.ops.object.join()
    obj=bpy.context.object
    geometry=obj.data
    mapping=[classify(m.name) for m in geometry.materials]
    bm=bmesh.new()
    bm.from_mesh(geometry)
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if not mapping[f.material_index]],context='FACES')
    for f in bm.faces:
        f.material_index=list(palette).index(mapping[f.material_index])
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00018)
    bm.to_mesh(geometry)
    bm.free()
    while geometry.uv_layers:
        geometry.uv_layers.remove(geometry.uv_layers[0])
    # Preserve polygon assignments while replacing source material slots.
    for i,(name,(rgb,metal,rough)) in enumerate(palette.items()):
        mat=bpy.data.materials.new(name)
        mat.diffuse_color=(*rgb,1)
        mat.metallic=metal
        mat.roughness=rough
        geometry.materials[i]=mat
    bpy.ops.object.material_slot_remove_unused()
    mod=obj.modifiers.new('Silhouette','DECIMATE')
    mod.ratio=min(1,(17500 if 'bus' in source.name else 11200)/len(geometry.polygons))
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.data.validate(clean_customdata=True)
    obj.data.update()
    bpy.ops.export_scene.gltf(filepath=str(directory/(source.stem+'-road.glb')),export_format='GLB',
        export_copyright='Adapted from '+source.stem+' by vinish.dev, CC BY 4.0. Simplified geometry and materials.')
    print('EXPORTED',source.stem,len(obj.data.polygons))
