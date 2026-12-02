# MakeHuman assets (CC0 1.0)

Used by `tools/blender/mhlib.py` and `tools/blender/make_hank_mh.py`. All files here were released as CC0 by the MakeHuman
project in September 2020 (see `LICENSE_makehuman.txt` and the header of each asset file). No attribution is required.
It is given anyway: MakeHuman, makehumancommunity.org.

| What | From | Notes |
|---|---|---|
| `base.obj`, `targets/*.target` | github.com/makehumancommunity/makehuman (`makehuman/data/3dobjs`, `makehuman/data/targets/macrodetails`) | base mesh hm08 and the macro morph targets |
| `pack/makehuman_system_assets_cc0.zip` (280,737,770 bytes, SHA-256 `B542127A8E25547C7C29C19F2D1D2ADB9A664C80396ECD694095DBC8028A0107`), unpacked to `pack/x/` | http://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip | clothes, skins, eyes, eyebrows, eyelashes, hair. Downloaded 2026-12-02 with the user's OK. |

Hank uses from the pack: `clothes/male_worksuit01` (bib overalls and shirt, recoloured), `clothes/shoes03` (boots),
`eyes/high-poly` with `eyes/materials/brown_eye.png`, `eyebrows/eyebrow005`, and the skin textures
`skins/middleage_caucasian_male` and `skins/middleage_african_male` (blended).

The scientist (`make_scientist.py`) also uses the macro targets `universal-male-{young,old}-*-minweight` /
`-minmuscle-*` (same repo folder, fetched 2026-12-02), and from the pack `clothes/male_casualsuit03` (shirt, trousers),
`clothes/male_casualsuit05` (its jacket, lengthened into the coat), `clothes/shoes03`, `eyes/high-poly` with
`eyes/materials/grey_eye.png`, `eyebrows/eyebrow010` and `skins/old_caucasian_male`.

Mara (`make_mara_mh.py`) uses the female macro targets `caucasian-female-{young,old}` and
`universal-female-{young,old}-{averagemuscle,maxmuscle}-{averageweight,minweight}` (same repo folder, fetched 2026-12-02), and
from the pack `clothes/female_casualsuit01` (undershirt, trousers), `clothes/male_casualsuit05` (jacket, lengthened into the
coat), `clothes/shoes03`, `eyes/high-poly` with `eyes/materials/green_eye.png`, `eyebrows/eyebrow009`, `eyelashes/eyelashes01`
and `skins/young_caucasian_female`.

Old Fenwick (`make_fenwick_mh.py`) uses the male macro targets with `maxweight` (same repo folder), and from the pack
`clothes/male_casualsuit03` (shirt, trousers), `clothes/male_casualsuit05` (jacket, grown into the pea coat),
`clothes/shoes03`, `eyes/high-poly` with `eyes/materials/grey_eye.png`, `eyebrows/eyebrow010`, `eyelashes/eyelashes01` and
`skins/old_caucasian_male`.

Tully (`make_tully_mh.py`) uses the male macro targets (same repo folder), and from the pack `clothes/male_casualsuit03`
(the long-sleeved shirt, grown into the sweater), `clothes/male_worksuit01` (bib overalls, made into the waders, and their
buckles), `clothes/shoes03`, `eyes/high-poly` with `eyes/materials/bluegreen_eye.png`, `eyebrows/eyebrow005`,
`eyelashes/eyelashes01` and `skins/young_caucasian_male`.
