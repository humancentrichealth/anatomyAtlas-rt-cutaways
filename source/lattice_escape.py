# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
from collections import deque
from itertools import product
from pathlib import Path
from struct import unpack_from
from sys import argv
from depth import norm,ray_hits,sub
import author as a

folder=Path(argv[1])/"fields-air/export"
field=next(folder.glob("*.sdfb"))
source=field.with_suffix(".10d")
size,spacing,top,distance,cell_at=a.decode_field(field)
origin=unpack_from("<3f",field.read_bytes(),12)
steps=tuple(tuple(sign*v for v in direction) for direction in product((0,1),repeat=3) if any(direction) for sign in (-1,1))
seed=cell_at((.5,32,0))
parents={seed:None}
queue=deque((seed,))
goal=None
while queue:
    cell=queue.popleft()
    if any(v in (0,n-1) for v,n in zip(cell,size)):
        goal=cell
        break
    for step in steps:
        nxt=tuple(x+y for x,y in zip(cell,step))
        if all(0<=q<n for q,n in zip(nxt,size)) and nxt not in parents and distance(nxt)>0:
            parents[nxt]=cell
            queue.append(nxt)
print("nodes",len(parents),"boundary",goal,"level",top,flush=True)
if goal:
    traced=[goal]
    while parents[traced[-1]] is not None:
        traced.append(parents[traced[-1]])
    surface=a.mesh_surface(source)
    for src,dst in zip(traced[-1:0:-1],traced[-2::-1]):
        p,q=([(o+u*h) for o,u,h in zip(origin,node,spacing)] for node in (src,dst))
        delta=sub(q,p)
        hits=[x for x in ray_hits(surface,p,delta) if x<=norm(delta)]
        if hits:
            print(p,q,[distance(src),distance(dst)],hits,flush=True)
