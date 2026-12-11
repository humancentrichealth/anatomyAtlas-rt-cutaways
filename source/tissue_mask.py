# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Publish a fail-closed tissue-only action for a raw full-field diagnostic plane."""
from hashlib import sha256
import json


def project(raw):
    assert raw["source_kind"]=="10d" and raw["schema"]=="qualia.sdfb-cutaway/v1"
    accepted=[]
    masked=[]
    offset=0
    for group in raw["pick_groups"]:
        region=group["surface_region"]
        if region in (0,1):
            assert group["first_index"]==offset
            accepted.append(group)
            offset+=group["index_count"]
        else:
            masked.append(group)
    assert offset%3==0 and all(g["surface_region"]==2 for g in masked)
    assert sum(g["index_count"] for g in masked)//3==raw["lumen_triangles"]
    return accepted,masked,offset


def action(path):
    blob=path.read_bytes()
    original=json.loads(blob)
    display,hidden,count=project(original)
    return {"schema":"qualia.sdfb-tissue-only-action/v1","action":"show-cutaway-tissue-only",
            "plane_abcd":original["plane_abcd"],"source_kind":"10d",
            "source_sha256":original["source_sha256"],
            "visibleSurfaceRegions":[0,1],"excludedSurfaceRegions":[2],
            "visibleTriangleCount":count//3,"cut_wall_triangles":original["cut_wall_triangles"],
            "lumen_triangles":0,"pick_groups":display,"excludedTriangleCount":sum(x["index_count"] for x in hidden)//3,
            "archiveMemberKey":"outputs/authoring/diagnostics/coronal-bronchial-bifurcation-native-unfiltered.json",
            "archiveSha256":sha256(blob).hexdigest(),"policy":"Dispatch tissue and outer-wall groups only. Never dispatch synthetic full-field cavity IDs in this exact mixed diagnostic."}


def visitor_group_allowed(action_packet,group):
    if action_packet["schema"]!="qualia.sdfb-tissue-only-action/v1":
        raise ValueError("Unrecognized tissue-only diagnostic action")
    return (group["surface_region"] in (0,1) and
            group in action_packet["pick_groups"] and group["index_count"]>0)
