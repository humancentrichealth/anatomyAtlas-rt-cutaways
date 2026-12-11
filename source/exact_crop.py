# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Try native clipping of the admitted stations before assembling paired walls."""
from pathlib import Path
import re
import author as a
from profiles import air
from sys import argv

def clip(name,mesh,x,sign):
    return f'let {name}=capability.invoke("hypermedia.manifold.bisect_plane",{{mesh:{mesh},plane_origin:[{x},0,0],plane_normal:[{sign},0,0],clear_outer:true,clear_inner:false,fill_cap:true}});'


def exact():
    inner=[air.ring(x,inner=True) for x in air.INNER_STATIONS]
    return (air.loft_invoke("native_outer",air.rings(air.STATIONS)),
            air.loft_invoke("native_inner",air.vibe_sections(inner)),
            clip("outer_one","native_outer",-0.0273,-1),
            clip("outer_two","outer_one",0.0293,1),
            clip("inner_one","native_inner",-0.0233,-1),
            clip("inner_two","inner_one",0.0253,1),
            air.difference_invoke("bronchial_wall","outer_two","inner_two"))

a.airway_calls=exact
folder=a.HERE/argv[1]
if "geometry" in argv:
    vibe=a.sculpt_vibe(2)+a.compile_mesh("regional","bronchial_wall","native-cropped-airway")
    leaf=a.run_native_source(folder,a.file_bank([vibe],{"airway.10d":"regional"}))/"airway.10d"
    print(a.geometry_record(leaf,1,screen=True),flush=True)
else:
    vibe=a.overlay_vibe(2)[0]
    if "base" in argv:
        vibe=re.sub(r", refinement_bounds: \[\[.*?\]\]", "", vibe)
    print(a.run_native_source(folder,vibe),flush=True)
