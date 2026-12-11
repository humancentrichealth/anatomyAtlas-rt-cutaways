# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Certified point-to-surface correspondence for sealed meshes after whole-assembly welding."""
from collections import defaultdict
from itertools import product
from math import floor

from depth import norm,radial_interval,sub


def surface_check(a, source, primary, tolerance=.000065, window=None):
    reference=a.mesh_surface(source)
    combined=[triangle for triangle in a.mesh_surface(primary)
              if min(p[0] for p in triangle)>-.071]
    assert reference and combined
    cell_size=.0009

    def point_key(p):
        return tuple(floor(q/cell_size) for q in p)

    def bins(surface):
        buckets=defaultdict(list)
        for face in surface:
            lo=tuple(min(v[i] for v in face)-tolerance for i in range(3))
            hi=tuple(max(v[i] for v in face)+tolerance for i in range(3))
            ranges=[range(floor(a/cell_size),floor(b/cell_size)+1) for a,b in zip(lo,hi)]
            for key in product(*ranges):
                buckets[key].append((face,lo,hi))
        return buckets

    def measured(subject,target):
        index=bins(target)
        points=set(p for face in subject for p in face)
        points.update(tuple(sum(v[axis] for v in face)/3 for axis in range(3)) for face in subject)
        distances=[]
        for p in points:
            if window is not None and not window[0]<=p[0]<=window[1]:
                continue
            candidate=[tri for tri,lo,hi in index.get(point_key(p),())
                       if all(lo[i]<=p[i]<=hi[i] for i in range(3))]
            distances.append(a.point_surface_distance(p,candidate) if candidate else 1.)
        return {"samples":len(points),"maximumResidualM":max(distances),
                "samplesExceedingTolerance":sum(v>tolerance for v in distances)}

    forward=measured(reference,combined)
    reverse=measured(combined,reference)
    return {"source":a.pin(source),"whole":a.pin(primary),"referenceTriangles":len(reference),
            "wholeComponentTriangles":len(combined),"referenceToWhole":forward,"wholeToReference":reverse,
            "toleranceM":tolerance,"registeredXWindowM":window,"method":"all vertices and triangle centroids in each native mesh toward actual triangles in the other",
            "pass":not any(x["samplesExceedingTolerance"] for x in (forward,reverse))}


def valve_profile(a,source):
    from profiles import VEIN_X
    surface=a.mesh_surface(source)
    section=[]
    for y in [-18,-8,-5,-3,-1,0,1,1.8,2.5,3.2,5,8,12,22]:
        a_,rear,front,d=radial_interval(surface,VEIN_X,y*.001)
        section.append({"yMm":y,"lumenRearZMm":1000*rear,"lumenFrontZMm":1000*front,
                        "lumenSpanMm":1000*(front-rear),"wallSpanMm":1000*(d-a_)})
    baseline=next(x for x in section if x["yMm"]==-5)
    cleft=min(section,key=lambda row:row["lumenSpanMm"])
    assert cleft["lumenSpanMm"]>1.0 and cleft["lumenSpanMm"]<.65*baseline["lumenSpanMm"]
    assert baseline["wallSpanMm"]>next(x["wallSpanMm"] for x in section if x["yMm"]==-18)
    wall_measurements=[]
    _,_,lumen_front,exterior=radial_interval(surface,VEIN_X,.0018)
    oblique=a.PLANES[2][1]
    for nominal in (.02,.35,.75,.98):
        position=(VEIN_X,.0018,lumen_front+nominal*(exterior-lumen_front))
        _,_,inner,outer=radial_interval(surface,*position[:2])
        measured=(position[2]-inner)/(outer-inner)
        raster="superficial-intimal-zone" if measured<.08 else "medial-support-zone" if measured<.7 else "adventitial-zone"
        wall_measurements.append({"pointM":position,"d":measured,"zone":raster,
            "planeResidualM":abs(sum(x*y for x,y in zip(oblique,position))+oblique[3]),
            "distanceFromLumenM":position[2]-inner})
    return {"source":a.pin(source),"sagittalNativeRadialProfile":section,"narrowestSample":cleft,
            "obliqueDepthSamples":wall_measurements,
            "depthScope":"Normalized demonstration zones along native venous wall. Histologic layer boundaries were not measured.",
            "sinusReference":baseline,"retainedSpanFraction":cleft["lumenSpanMm"]/baseline["lumenSpanMm"],
            "scope":"Static opposed inward wall leaflets with cropped, closed demonstration ends.","pass":True}


def registered_face_order(a, vein, airway, direct):
    vessel=a.mesh_surface(vein)
    bronchial=a.mesh_surface(airway)
    total=a.mesh_surface(direct)
    assert len(total)==len(vessel)+len(bronchial)
    records=[]
    for label,source,group in (
        ("vein",vessel,total[:len(vessel)]),
        ("bronchial",bronchial,total[len(vessel):]),
    ):
        residuals=[min(max(norm(sub(p,y[(i+phase)%3])) for i,p in enumerate(x))
                       for phase in range(3)) for x,y in zip(source,group,strict=True)]
        record={"maxResidualM":max(residuals),"pass":max(residuals)<.000004}
        records.append({"component":label,"faceCount":len(source),**record})
    return {"reference":a.pin(direct),"parts":records,
            "pass":all(r["pass"] for r in records)}


def coronal_overlap(a, source, anatomical_reference, plane, window=(-.015,.015)):
    def clip(points,edge,greater):
        accepted=lambda p:(p[0]>=edge if greater else p[0]<=edge)
        out=[]
        for p,q in zip(points,points[1:]+points[:1]):
            if accepted(p):
                out.append(p)
            if accepted(p)!=accepted(q):
                r=(edge-p[0])/(q[0]-p[0])
                out.append((edge,p[1]+r*(q[1]-p[1])))
        return out

    def polygon(path):
        section=a.cut_contours(a.mesh_surface(path),plane,keep_polygon=True)
        areas=sorted(section["cavities"],key=lambda x:x["areaMm2"],reverse=True)
        assert section["openVertices"]==0 and areas
        central=areas[0]["polygonOnPlaneM"]
        points=clip(clip(central,window[0],True),window[1],False)
        area=abs(sum(p[0]*q[1]-q[0]*p[1] for p,q in zip(points,points[1:]+points[:1])))*.5e6
        return points,area

    def segment(point,a,b):
        d=sub(b,a)
        divisor=sum(x*x for x in d)
        if divisor<=1e-26:
            return norm(sub(point,a))
        t=max(0,min(1,sum(x*y for x,y in zip(sub(point,a),d))/divisor))
        return norm(sub(point,tuple(p+t*v for p,v in zip(a,d))))

    def distance(first,second):
        edges=list(zip(second,second[1:]+second[:1]))
        return max(min(segment(p,a,b) for a,b in edges) for p in first)

    reference,reference_area=polygon(anatomical_reference)
    section,section_area=polygon(source)
    first=distance(reference,section)
    second=distance(section,reference)
    return {"nativeCrop":a.pin(source),"nativeReference":a.pin(anatomical_reference),"plane":plane,"commonXWindowM":window,
            "referenceAreaMm2":reference_area,"cropAreaMm2":section_area,"areaDifferenceMm2":abs(reference_area-section_area),
            "referenceToCropMaximumM":first,"cropToReferenceMaximumM":second,
            "referenceVertices":len(reference),"cropVertices":len(section),
            "pass":max(first,second)<.000070 and abs(reference_area-section_area)<1.0}
