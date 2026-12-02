"""Preview renders of a built survivor GLB (what the game loads):
    blender -b --factory-startup --python tools/blender/render_survivor.py -- <glb> <out_prefix>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, charlib as C
glb, out = sys.argv[sys.argv.index('--') + 1:][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
print('rendered', C.render_views(out))
