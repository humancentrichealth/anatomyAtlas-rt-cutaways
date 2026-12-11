# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Run a real near/far pick and clearance witness against the packed native files."""
from math import radians
from pathlib import Path
from sys import argv

import depth as d


def interpolate(a,b,count=13):
    return [a+(b-a)*i/(count-1) for i in range(count)]


def witness(a,organ_path,micro_path,full_path):
    airway=a.mesh_surface(organ_path)
    full=a.mesh_surface(full_path)
    local_micro=a.mesh_surface(micro_path)
    frame=d.register(airway)
    full_frame=d.register(full)
    micro=d.mapped_tile(local_micro,frame)
    assert frame["maxNormalRegistrationResidualM"] < .000008,frame
    origin_error=d.norm(d.sub(frame["originM"],full_frame["originM"]))
    assert origin_error < .000007,origin_error
    axis=frame["axesToOrgan"][2]
    selected_u,selected_v=.000011,0
    _,_,inner,outer=d.normal_interval(airway,frame,selected_u,selected_v)

    def point(z):
        return d.world_from_tile(frame,(selected_u,selected_v,z))

    def path(start,end):
        return [point(z) for z in interpolate(start,end)]

    source_near=path(inner-.0008,inner-.000170)
    source_far=path(outer+.075,outer+.025)
    bad_path=path(inner-.0004,inner+.000065)
    trans_barrier=path(inner-.00021,inner-.000012)
    near=d.camera(airway,frame,source_near,a.point_surface_distance,.000024,.000030,radians(27),collision_surfaces=full+micro)
    far=d.camera(airway,frame,source_far,a.point_surface_distance,.001,.002,radians(25),medium="exterior",collision_surfaces=full)
    blocked=d.camera(airway,frame,bad_path,a.point_surface_distance,.000024,.000030,radians(27),collision_surfaces=full+micro)
    narrow=d.camera(airway,frame,trans_barrier,a.point_surface_distance,.000024,.000030,radians(27),collision_surfaces=full+micro)
    near_hit=d.ray_hits(full,source_near[-1],axis)[0]
    far_hit=d.ray_hits(full,source_far[-1],d.scale(axis,-1))[0]
    microscope_hits=d.ray_hits(micro,source_near[-1],axis)
    assert microscope_hits, "Microscope ray misses cellular geometry"
    rays={
        "nearNativeMucosa":{"pointM":d.add(source_near[-1],d.scale(axis,near_hit)),"travelM":near_hit,
          "region":a.ASSET_IRI+"#ciliated-epithelium","source":a.pin(full_path)},
        "farNativeOuterWall":{"pointM":d.sub(source_far[-1],d.scale(axis,far_hit)),"travelM":far_hit,
          "region":a.ASSET_IRI+"#deep-supporting-wall","source":a.pin(full_path)},
        "registeredMicroscopeHit":{"pointM":d.add(source_near[-1],d.scale(axis,microscope_hits[0])),
          "travelM":microscope_hits[0],"intersectionCount":len(microscope_hits),"source":a.pin(micro_path)},
    }
    picks={}
    expected=(("near-epithelium",.000022,"ciliated-epithelium"),
              ("lamina-propria",.000135,"lamina-propria"),
              ("submucosal",.00060,"submucosal-wall"),
              ("deep",.00120,"deep-supporting-wall"),
              ("outer-boundary",outer-inner,"deep-supporting-wall"))
    for key,depth,region in expected:
        xyz=point(inner+depth)
        pick=d.depth_pick(airway,frame,"bronchial",xyz)
        assert pick["result"]=="picked" and pick["region"]==region,(key,pick)
        picks[key]={"worldPointM":xyz,"selectedIri":a.ASSET_IRI+"#"+pick["region"],**pick}
    denied={}
    for key,region,xyz in (
        ("wrong-compartment","venous",point(inner+.000020)),
        ("outside-roi","bronchial",d.world_from_tile(frame,(.006,0,.000040))),
        ("lumen-is-not-tissue","bronchial",point(inner-.000080)),
        ("outside-outer-wall","bronchial",point(outer+.000220)),
    ):
        result=d.depth_pick(airway,frame,region,xyz)
        assert result["result"]=="denied",result
        denied[key]={"worldPointM":xyz,**result}
    assert near["result"]==far["result"]=="clear" and blocked["result"]==narrow["result"]=="denied"
    assert abs(near_hit-.00017)<.000010 and abs(far_hit-.025)<.000010
    mesh_bounds=a.mesh_sections(micro_path)[2:]
    physical_extent=[(hi-lo)*d.MICRO_SCALE for lo,hi in zip(*mesh_bounds)]
    assert all(0.00003<length<.0003 for length in physical_extent)
    return {"copyright":a.RIGHTS,"license":a.LICENSE,"licenseIri":a.LICENSE_IRI,
            "inputLeaf":a.pin(organ_path),"organPrimary":a.pin(full_path),"cellularLeaf":a.pin(micro_path),
            "registration":frame,"fullPrimaryOriginResidualM":origin_error,"cellularPhysicalExtentM":physical_extent,
            "camera":{"nearValid":near,"farValid":far,"wallCollisionDenied":blocked,"nearClipCollisionDenied":narrow},
            "nativeSurfaceRays":rays,"depthPicks":picks,"deniedPicks":denied,
            "depthDefinition":"d is distance in physical metres from the native inward normal intersection divided by the measured tissue span on the same ray.",
            "cameraScope":"A swept camera-center sphere and enclosing near-plane cone diagonal, with exact triangle distance samples and an arc-length bound between them.",
            "syntheticPublicReference":True,"runtimePortability":"offline independent geometry witness tied to native pack bytes","pass":True}


if __name__=="__main__":
    import author as a
    src=Path(argv[1])
    tile=Path(argv[2])
    body=Path(argv[3])
    content=witness(a,src,tile,body)
    a.write_json(Path(argv[4]),content)
