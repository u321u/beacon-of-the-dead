# Weapon & first-person arm assets

All first-person guns and gloved arms in `public/models/weapons/` are **original models made for Beacon of the Dead**,
generated from code by `tools/build_weapons.mjs` (`node tools/build_weapons.mjs`; three.js hard-surface modelling:
bevelled side-profile extrusions, chamfered lathed barrels/optics, creased normals, exported with GLTFExporter). The gloved
arms are made in Blender by `tools/blender/make_arms.py` (metaball hand/forearm per pose, voxel-remeshed and decimated,
vertex-coloured; one hand mesh per gun, posed onto that gun's grip/fore-end by a contact solver). No third-party meshes or textures are included, so there is nothing to attribute and no licence
obligation. The designs are generic (no real-world or game trademarks, logos or names).

| File | Content | Author | Source | Licence |
|------|---------|--------|--------|---------|
| `pistol.glb` | polymer-frame service pistol | Beacon of the Dead project (generated) | `tools/build_weapons.mjs` | project-owned |
| `smg.glb` | compact SMG, folding stock | Beacon of the Dead project (generated) | same | project-owned |
| `ar.glb` | carbine, red-dot, angled foregrip | Beacon of the Dead project (generated) | same | project-owned |
| `dmr.glb` | marksman rifle, scope | Beacon of the Dead project (generated) | same | project-owned |
| `sg.glb` | pump shotgun, ghost-ring sights, side saddle | Beacon of the Dead project (generated) | same | project-owned |
| `lmg.glb` | belt-fed LMG, ammo box, red-dot | Beacon of the Dead project (generated) | same | project-owned |
| `revolver.glb` | six-shot revolver, wood grip | Beacon of the Dead project (generated) | same | project-owned |
| `coach.glb` | side-by-side coach gun | Beacon of the Dead project (generated) | same | project-owned |
| `arms.glb` | gloved hands posed per gun (`hand_<r/l>_<gun>`, `hand_l_free`) + rolled jacket sleeves (`sleeve_r/l`, pose transforms in extras) | Beacon of the Dead project (generated) | `tools/blender/make_arms.py` | project-owned |

Surface materials (metal, polymer, fabric) are the game's own procedural textures (`src/textures.js`), swapped in by
material name at load time. The wonder weapons (Hailstorm/fifty, ray, tide, spud), the launcher (rl) and the siren cans
remain procedural (`src/weapons.js`).

## Third-party sources evaluated and not used (2026-11)

| Candidate | Licence | Why not used |
|-----------|---------|--------------|
| Quaternius gun packs | CC0 | low-poly flat-colour style, clashes with the realistic zombies |
| Kenney Blaster Kit | CC0 | stylised sci-fi blasters |
| pichuliru "CC0 Flat Guns West/East" (itch.io / OpenGameArt) | CC0 | flat stylised shading |
| OpenGameArt "low poly fps rifle and hands" | CC0 | single low-poly rifle, would not match the rest |
| PSX-style rifles (plewr, itch.io) | CC0 | deliberately retro low-res look |
| Sketchfab "firearms kit (10) cc0" | listed CC0 but filed as CC-BY by the site | ambiguous licence, 1.3M triangles |
| Poly Haven | CC0 | no firearms in the library |

If a third-party asset is ever added, record it here: name, author, source URL, licence, and the attribution text.
