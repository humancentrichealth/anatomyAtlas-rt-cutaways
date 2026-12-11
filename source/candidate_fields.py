# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Read candidate signed fields and report the designated physical compartment."""
from pathlib import Path
from sys import argv
import json
import author as a

for candidate in argv[1:]:
    root=Path(candidate)/"fields-air/export"
    fields=list(root.glob("*.sdfb"))
    if not fields:
        print(candidate,"pending",flush=True)
        continue
    field=fields[0]
    src=field.with_suffix(".10d")
    _,_,lo,hi=a.mesh_sections(src)
    crops=(lo[0]+.002,hi[0]-.002)
    anchors,walls=a.FIELD_LANDMARKS[1]
    selected=lambda values:tuple(x for x in values if crops[0]<x[1][0]*.001<crops[1])
    a.FIELD_LANDMARKS=(a.FIELD_LANDMARKS[0],(selected(anchors),selected(walls)))
    j=a.field_probe(field,1)
    print(candidate,j["pass"],j["openBoundary"],j["positiveNodesDiscovered"],
          [(x["landmark"],round(x["signedDistanceM"]*1000,3),x["connected"]) for x in j["anchors"]],
          [(x["landmark"],round(x["signedDistanceM"]*1000,3)) for x in j["tissueWitnesses"]],flush=True)
    for p in (root/"sections").glob("*.json"):
        d=json.loads(p.read_bytes())
        print(p.name,d["cut_wall_triangles"],d["lumen_triangles"],flush=True)
    a.FIELD_LANDMARKS=(a.FIELD_LANDMARKS[0],(anchors,walls))
