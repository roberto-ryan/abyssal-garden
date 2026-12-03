# Assets

Everything in this folder is made by `source/assets.mjs` (`npm run assets` in `source/`) and
`source/bake_hands.py` (`python3 bake_hands.py`) from the sources below.
All of them are released under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) (public domain).
The converters turn, scale and thin out the meshes; the textures are the originals, except the glove,
which is a scanned fabric retinted for a diver's glove.

| Files | In the game | Source |
|---|---|---|
| `leaper*` | Leaper | *Limulus polyphemus* (Atlantic horseshoe crab), 3D scan, Smithsonian National Museum of Natural History, Invertebrate Zoology. [Record](http://n2t.net/ark:/65665/3faf99bfb-092d-41e8-b9f1-404ea6f35f69) |
| `spitter*` | Spitter | *Diodon hystrix* (spot-fin porcupinefish), USNM 195928, 3D scan, Smithsonian National Museum of Natural History, Division of Fishes. [Record](http://n2t.net/ark:/65665/3f878a823-d6e9-4282-ad96-57e448c7f6ec) |
| `stalker*` | Stalker | *Grapsus planifrons* (shore crab), 3D scan, Smithsonian National Museum of Natural History, Invertebrate Zoology. [Record](http://n2t.net/ark:/65665/3498a25b8-2d98-44bb-bf02-dd4871cdc7b0) |
| `caster*` | Caster | *Pycnopodia helianthoides* (sunflower sea star), 3D scan, Smithsonian National Museum of Natural History, Invertebrate Zoology. [Record](http://n2t.net/ark:/65665/397c8cc0d-359e-4f3c-99a8-eccd218b60cb) |
| `rifle*`, `rifle2*` | Rifle | [Bolt Action Rifle 7.62](https://polyhaven.com/a/bolt_action_rifle_7_62) by Mateusz Sadek, Poly Haven |
| `hands0*`, `hands1*`, `hands2*` | The diver's hands | [MakeHuman](http://www.makehumancommunity.org) 1.2 base mesh and default skeleton (CC0, see `LICENSE.md` in the MakeHuman repository) |
| `hands_c.jpg`, `hands_n.jpg`, `hands_o.jpg` | The gloves' material | [Scuba Suede](https://polyhaven.com/a/scuba_suede) by colormass (photography) and Rico Cilliers (processing), Poly Haven |

The scans come from [Smithsonian Open Access](https://www.si.edu/openaccess) through [3d.si.edu](https://3d.si.edu).
The hands are the MakeHuman base mesh's own right and left hand and forearm, posed onto each weapon's
grip by `source/bake_hands.py`, with per-vertex ambient occlusion baked into the spare vertex slot.
Their glove is sampled triplanar in the shader (`W_TEX`, kind 6), so it needs no uv layout.
CC0 asks for no credit; it is given here anyway.
