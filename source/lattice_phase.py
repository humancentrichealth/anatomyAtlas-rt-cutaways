# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Choose a 48-grid phase that resolves the original closed native wall with no raw aliases."""
from collections import defaultdict,deque
from itertools import product
from math import floor
from pathlib import Path
from sys import argv

import author as a
from depth import ray_hits

source=next(Path(argv[1],"fields-air/export").glob("*.10d"))
surface=a.mesh_surface(source)
_,_,lo,hi=a.mesh_sections(source)
bins=defaultdict(list)
side=.002
for tri in surface:
    xmin,xmax=sorted(v[0] for v in tri)[::2]
    ymin,ymax=sorted(v[1] for v in tri)[::2]
    for bin_ in product(range(floor(xmin/side),floor(xmax/side)+1),range(floor(ymin/side),floor(ymax/side)+1)):
        bins[bin_].append((tri,xmin,xmax,ymin,ymax))
steps=[tuple(sign*v for v in d) for d in product((0,1),repeat=3) if any(d) for sign in (-1,1)]
anchors=[point for tag,point in a.FIELD_LANDMARKS[1][0] if lo[0]+.002<point[0]*.001<hi[0]-.002]
m=48
for pad in (float(s) for s in argv[2:]):
    origin=tuple(x-pad for x in lo)
    step=tuple((b-a_+2*pad)/(m-1) for a_,b in zip(lo,hi))
    grid=[[o+i*d for i in range(m)] for o,d in zip(origin,step)]
    insides=set()
    for i,x in enumerate(grid[0]):
        for j,y in enumerate(grid[1]):
            tris=[t for t,x0,x1,y0,y1 in bins[(floor(x/side),floor(y/side))] if x0<=x<=x1 and y0<=y<=y1]
            if not tris:
                continue
            distances=ray_hits(tris,(x,y,origin[2]-.02),(0,0,1))
            if len(distances)<4:
                continue
            # Airway has two disjoint surfaces with oppositely ordered winding.
            # A region with layer count 2 is the inner captured airway; a count
            # 0 region belongs to exterior unless bracketed by the exterior wall.
            for k,z in enumerate(grid[2]):
                inside_layers=sum(t<z-origin[2]+.02 for t in distances)
                if inside_layers in (2,4) and inside_layers<len(distances):
                    # Determine true inside by central ray reach below.
                    insides.add((i,j,k))
    centres=[tuple(round((p*.001-o)/s) for p,o,s in zip(c,origin,step)) for c in anchors]
    visited={centres[0]}
    queue=deque(visited)
    gate=True
    crossings=set()
    while queue:
        cell=queue.popleft()
        for d in steps:
            n=tuple(x+y for x,y in zip(cell,d))
            if not all(0<=i<m for i in n) or n in visited:
                continue
            if n in insides:
                visited.add(n)
                queue.append(n)
    # Assure every one of the chosen lattice edges between inside and exterior
    # is blocked. Exact signed orientation surfaces are checked with ray normal
    # intersections for the outside candidate point.
    outward=0
    edges=[]
    for c in visited:
        for d in steps:
            n=tuple(x+y for x,y in zip(c,d))
            if n in insides or not all(0<=i<m for i in n):
                continue
            x,y,z=tuple(grid[axis][index] for axis,index in enumerate(n))
            tris=[t for t,x0,x1,y0,y1 in bins[(floor(x/side),floor(y/side))] if x0<=x<=x1 and y0<=y<=y1]
            ts=ray_hits(tris,(x,y,origin[2]-.02),(0,0,1))
            before=sum(t<z-origin[2]+.02 for t in ts)
            if before%2==0:
                outward+=1
                if len(edges)<3:
                    edges.append(tuple(round(v*1000,3) for v in (x,y,z)))
    print(pad,len(visited),[p in visited for p in centres],outward,edges,flush=True)
