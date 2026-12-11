# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Independent native triangle barriers for the signed-lattice compartment graph."""
from collections import defaultdict,deque
from itertools import product
from math import floor
from struct import unpack_from

from depth import norm,ray_hits,sub


def signed_topology(a,field,source,scope):
    surface=a.mesh_surface(source)
    size,spacing,level,value,to_cell=a.decode_field(field)
    origin=unpack_from("<3f",field.read_bytes(),12)
    _,_,lo,hi=a.mesh_sections(source)
    anchor_rows,wall_rows=a.FIELD_LANDMARKS[scope]
    selected=[(tag,point,to_cell(point)) for tag,point in anchor_rows
              if lo[0]+.002<point[0]*.001<hi[0]-.002]
    steps=[tuple(sign*v for v in d)
           for d in product((0,1),repeat=3) if any(d) for sign in (-1,1)]
    side=.0026
    bins=defaultdict(list)
    record=[]
    for i,triangle in enumerate(surface):
        lower=tuple(min(p[j] for p in triangle) for j in range(3))
        upper=tuple(max(p[j] for p in triangle) for j in range(3))
        record.append((triangle,lower,upper))
        for point in product(*(range(floor(x/side),floor(y/side)+1) for x,y in zip(lower,upper))):
            bins[point].append(i)

    def physical(cell):
        return tuple(o+c*d for o,c,d in zip(origin,cell,spacing))

    def edge_intersections(first,second):
        low=tuple(min(x,y) for x,y in zip(first,second))
        high=tuple(max(x,y) for x,y in zip(first,second))
        candidates=set()
        for point in product(*(range(floor(x/side),floor(y/side)+1) for x,y in zip(low,high))):
            candidates.update(bins[point])
        triangles=[face for i in candidates for face,a0,a1 in (record[i],)
                   if all(v<=b and w>=a for v,w,a,b in zip(a0,a1,low,high))]
        direction=sub(second,first)
        limit=norm(direction)
        return [q for q in ray_hits(triangles,first,direction) if q<=limit+.00000005]

    seed=selected[0][2]
    assert value(seed)>0
    trace=deque([seed])
    marked={seed}
    rejected=set()
    examples=[]
    outside=False
    while trace:
        point=trace.popleft()
        if any(i in (0,k-1) for i,k in zip(point,size)):
            outside=True
            break
        first=physical(point)
        for direction in steps:
            nxt=tuple(x+y for x,y in zip(point,direction))
            if not all(0<=i<k for i,k in zip(nxt,size)) or nxt in marked or value(nxt)<=0:
                continue
            key=tuple(sorted((point,nxt)))
            if key in rejected:
                continue
            second=physical(nxt)
            intersections=edge_intersections(first,second)
            if intersections:
                rejected.add(key)
                if len(examples)<16:
                    examples.append({"edgeM":(first,second),"meshIntersectionsAlongEdgeM":intersections,
                                     "gridValuesM":(value(point),value(nxt))})
                continue
            trace.append(nxt)
            marked.add(nxt)
    anchors=[{"landmark":tag,"pointMm":p,"connected":cell in marked,"signedM":value(cell)} for tag,p,cell in selected]
    return {"source":a.pin(source),"signedField":a.pin(field),"level":level,"connectedPositiveNodes":len(marked),
            "positiveEdgesRejectedByPhysicalWall":len(rejected),"edgeExamples":examples,"reachesExterior":outside,
            "anchors":anchors,"pass":not outside and all(p["connected"] for p in anchors),
            "interpretation":"Physical mesh-intersection filter applied independently to every accepted positive-neighbour edge. Raw sign-only result is reported separately."}
