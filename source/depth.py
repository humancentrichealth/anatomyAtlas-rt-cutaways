# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Rigid registration and geometry-derived camera and tissue picks for RT-CUTAWAYS."""
from collections import Counter
from math import cos,degrees,isfinite,pi,sin,sqrt,tan

BRONCHIAL_XY=(-.030,-.029)
TEST_BASIS=(.0,.0,1.)
MICRO_SCALE=.001
MICRO_WIDTH_M=.000246
MICRO_DEPTH_M=.000210

# The nearer two bands use histology-inspired physical thicknesses.
# Deeper categories describe intervals of this benchmark rather than plate-specific histology.
BANDS=(
    ("ciliated-epithelium",0,.000045),
    ("lamina-propria",.000045,.000250),
    ("submucosal-wall",.000250,.000900),
    ("deep-supporting-wall",.000900,None),
)


def norm(values):
    return sqrt(sum(v*v for v in values))


def sub(a,b):
    return tuple(x-y for x,y in zip(a,b))


def add(a,b):
    return tuple(x+y for x,y in zip(a,b))


def scale(a,k):
    return tuple(x*k for x in a)


def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def unit(direction):
    size=norm(direction)
    if not size or not isfinite(size):
        raise ValueError("Ray direction must be finite and nonzero")
    return scale(direction,1/size)


def ray_hits(surface,origin,direction):
    """Sorted proper native triangle intersections, deduplicated at shared edges."""
    direction=unit(direction)
    hits=[]
    for a,b,c in surface:
        e1,e2=sub(b,a),sub(c,a)
        n=cross(direction,e2)
        determinant=dot(e1,n)
        if abs(determinant)<1e-15:
            continue
        clearance=sub(origin,a)
        u=dot(clearance,n)/determinant
        side=cross(clearance,e1)
        v=dot(direction,side)/determinant
        d=dot(e2,side)/determinant
        if d>=0 and u>=-1e-8 and v>=-1e-8 and u+v<=1+1e-8:
            hits.append(d)
    hits.sort()
    return [v for i,v in enumerate(hits) if i==0 or v-hits[i-1]>1e-7]


def radial_interval(surface,x,y):
    start=(x,y,-.12)
    crossings=[start[2]+distance for distance in ray_hits(surface,start,TEST_BASIS)]
    if len(crossings)!=4:
        raise ValueError(f"Expected four oriented interfaces at {(x,y)}, observed {crossings}")
    return crossings


def world_from_tile(registration,local):
    origin=tuple(registration["originM"])
    for axis,coordinate in zip(registration["axesToOrgan"],local):
        origin=add(origin,scale(axis,coordinate))
    return origin


def normal_interval(surface,registration,u,v):
    datum=world_from_tile(registration,(u,v,0))
    axis=registration["axesToOrgan"][2]
    origins=sub(datum,scale(axis,.12))
    hits=[x-.12 for x in ray_hits(surface,origins,axis)]
    if len(hits)!=4:
        raise ValueError(f"Expected four oriented interfaces at {(u,v)}, observed {hits}")
    return hits


def register(surface):
    x,y=BRONCHIAL_XY
    _,_,inner,_=radial_interval(surface,x,y)
    step=.000065
    gradients=[(radial_interval(surface,x+(step if i==0 else 0),y+(step if i==1 else 0))[2]-
                radial_interval(surface,x-(step if i==0 else 0),y-(step if i==1 else 0))[2])/(2*step) for i in range(2)]
    east=unit((1,0,gradients[0]))
    normal=unit((-gradients[0],-gradients[1],1))
    north=unit(cross(normal,east))
    out={"originM":(x,y,inner),"axesToOrgan":(east,north,normal),
         "physicalMetresPerNativeLocalMetre":MICRO_SCALE,
         "tileScope":"Bronchial mucosal sample with tangent frame measured from the native luminal surface"}
    landmarks=[]
    for u,v in ((0,0),(-MICRO_WIDTH_M/2,-MICRO_DEPTH_M/2),
                (-MICRO_WIDTH_M/2,MICRO_DEPTH_M/2),(MICRO_WIDTH_M/2,-MICRO_DEPTH_M/2),
                (MICRO_WIDTH_M/2,MICRO_DEPTH_M/2)):
        _,_,offset,outer=normal_interval(surface,out,u,v)
        landmarks.append({"tileUvM":(u,v),"wallPointM":world_from_tile(out,(u,v,offset)),
                          "wallThicknessM":outer-offset,"normalRegistrationResidualM":offset})
    out["landmarks"]=landmarks
    out["maxNormalRegistrationResidualM"]=max(abs(p["normalRegistrationResidualM"]) for p in landmarks)
    return out


def mapped_tile(surface,registration):
    return [tuple(world_from_tile(registration,scale(p,MICRO_SCALE)) for p in tri) for tri in surface]


def local_coordinates(registration,point):
    return tuple(dot(sub(point,registration["originM"]),axis) for axis in registration["axesToOrgan"])


def depth_pick(surface,registration,region,point):
    if region!="bronchial":
        return {"result":"denied","reason":"compartment-mismatch"}
    if len(point)!=3 or not all(isfinite(q) for q in point):
        return {"result":"denied","reason":"nonfinite-position"}
    u,v,w=local_coordinates(registration,point)
    if abs(u)>MICRO_WIDTH_M/2 or abs(v)>MICRO_DEPTH_M/2:
        return {"result":"denied","reason":"outside-registered-tile"}
    _,_,inner,outer=normal_interval(surface,registration,u,v)
    depth=w-inner
    thickness=outer-inner
    if depth < -1e-8 or depth > thickness+1e-8:
        return {"result":"denied","reason":"outside-tissue-depth"}
    depth=max(0,min(thickness,depth))
    for iri,lower,upper in BANDS:
        if depth>=lower and (upper is None or depth < upper):
            return {"result":"picked","region":iri,"d":depth/thickness,"wallThicknessM":thickness,
                    "distanceFromLumenM":depth,"inwardInterfaceM":inner,"outerInterfaceM":outer}
    raise ValueError("Incomplete registered radial material bands")


def camera(surface,registration,path,distance_to_surface,near_clip,radius,half_vertical_fov,
           aspect=1.0,medium="lumen",collision_surfaces=None):
    """Conservative clearance via the 1-Lipschitz surface distance per sample interval."""
    colliders=surface if collision_surfaces is None else collision_surfaces
    colliders=[(triangle,tuple(min(v[i] for v in triangle) for i in range(3)),
                tuple(max(v[i] for v in triangle) for i in range(3))) for triangle in colliders]
    intervals={}
    longest=max(norm(sub(p,q)) for p,q in zip(path,path[1:]))
    near_diagonal=near_clip*sqrt(1+(1+aspect*aspect)*tan(half_vertical_fov)**2)
    required=max(radius,near_diagonal)+.000008
    signed_domains=[]
    distances=[]
    for point in path:
        u,v,w=local_coordinates(registration,point)
        key=(round(u,10),round(v,10))
        if key not in intervals:
            intervals[key]=normal_interval(surface,registration,u,v)
        hits=intervals[key]
        _,back,lo,hi=hits
        upper=min(abs(w-boundary) for boundary in hits)+.000010
        candidates=[t for t,a,b in colliders if all(l-upper<=p<=h+upper for p,l,h in zip(point,a,b))]
        distances.append(distance_to_surface(point,candidates))
        signed_domains.append(back<w<lo if medium=="lumen" else w>hi)
    lower_bound=min(distances)-longest/2
    return {"nearClipM":near_clip,"radiusM":radius,"halfVerticalFieldOfViewDeg":degrees(half_vertical_fov),
            "nearestSampleDistanceM":min(distances),"continuousLowerBoundM":lower_bound,
            "requiredClearanceM":required,"marginM":lower_bound-required,"pathSamples":path,
            "allSamplePointsInIntendedMedium":all(signed_domains),
            "result":"clear" if lower_bound>required and all(signed_domains) else "denied"}


def microscope_geometry(a):
    """Create a cellular layer tile in a 1000:1 metre workspace for native rendering."""
    rows=[a.HEADER.replace("# ","// "),'requires [capability("capability.invoke")];']
    parts=[]
    for iy in range(9):
        for ix in range(12):
            key=f"cell_{iy:02d}_{ix:02d}"
            x=(ix-5.5)*.017+.002*(iy%2)
            y=(iy-4)*.020
            shift=(.0016*sin(.7*ix+.9*iy))
            length=.031+.004*sin(.3*ix+iy)
            radial=(
                (.004,.0054),(.001,.0065),(-.006,.0076),(-.015,.0072),
                (-.024,.0052),(-length,.0046),
            )
            rings=[[(x+radius*cos(t),y+radius*.86*sin(t),z+shift+.036)
                    for t in (2*pi*j/14 for j in range(14))]
                   for z,radius in radial]
            rows.append(a.loft_invoke(key,a.vibe_sections(rings),"linear",samples=1))
            parts.append(key)
            for k in range(2):
                cil=f"{key}_cilium_{k}"
                hx=x+(.0025 if k else -.0026)
                cilia=[[(hx+arch+.00065*cos(t),y+.00065*sin(t),z+shift+.036)
                        for t in (2*pi*j/10 for j in range(10))]
                       for z,arch in ((-length-.0005,0),(-length-.0038,.0005),(-length-.007,.0015))]
                rows.append(a.loft_invoke(cil,a.vibe_sections(cilia),"linear",samples=1))
                parts.append(cil)
    rows.extend((a.assemble_vibe("epithelial_region",parts),a.weld("epithelial_tile","epithelial_region")))
    rows.append(a.compile_mesh("micro","epithelial_tile","bronchial-ciliated-epithelial-tile"))
    entries={"microscopy/bronchial-ciliated-epithelium.10d":"micro"}
    return a.file_bank(rows,entries),entries
