# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Port admitted Wave 61 stations and add a separate adult venous valve specimen."""
from math import cos,exp,pi,sin
from pathlib import Path
import importlib.util

PRECEDENT = Path(__file__).resolve().parents[2]/"anatomy-wave61/resp-bronchial-tree-r2"
AIRWAY_MEMBER = "adult-bilateral-tracheobronchial-tree-and-segmental-lobar-lumens.10d"
AIRWAY_NATIVE = PRECEDENT/"canonical/export"/AIRWAY_MEMBER
spec = importlib.util.spec_from_file_location("retained_airway_author",PRECEDENT/"author.py")
air = importlib.util.module_from_spec(spec)
spec.loader.exec_module(air)

VEIN_X=-.081
VEIN_Z=.002


def airway_calls():
    return (
        air.loft_invoke("bronchial_envelope",air.rings(air.STATIONS)),
        air.loft_invoke("bronchial_lumen",air.rings(air.INNER_STATIONS,inner=True)),
        air.difference_invoke("bronchial_wall","bronchial_envelope","bronchial_lumen"),
    )


def cropped_airway_calls():
    """Central registered airway with sealed lateral caps outside the observed stations."""
    outer=(-.043,*tuple(x for x in air.STATIONS if -.042<x<.046),.047)
    inner=(-.038,*tuple(x for x in air.INNER_STATIONS if -.037<x<.041),.042)
    return (
        air.loft_invoke("bronchial_envelope",air.rings(outer)),
        air.loft_invoke("bronchial_lumen",air.rings(inner,inner=True)),
        air.difference_invoke("bronchial_wall","bronchial_envelope","bronchial_lumen"),
    )


def venous_rings(interior=False):
    """External sinus and the inward faces of hinged cusps, in dissection coordinates."""
    if interior:
        profiles=(
            (-29,1,1),(-27,3.2,3.2),(-22,3.7,4.2),(-16,3.9,4.3),(-10,4.0,4.4),
            (-7,4.5,5.2),(-5,4.9,5.6),(-3.5,4.9,5.7),(-2,4.8,5.7),(-1,4.8,5.6),
            (0,4.6,5.2),(1,4.3,5.0),(2,4.3,4.8),(3.2,4.3,4.7),(4.5,4.2,4.8),
            (6,4.1,4.8),(8.5,4.0,4.6),(12,3.8,4.3),(19,3.6,4.25),(25,3.6,4.05),
            (29,3.2,3.7),(31,2,2.4),
        )
    else:
        profiles=(
            (-35,1.4,1.4),(-32,5.0,5.2),(-29,5.9,6.2),(-21,6.2,6.8),(-12,6.5,7.2),
            (-8,7.1,8.6),(-5,7.7,9.0),(-2,7.8,9.2),(1,7.3,8.6),(4,7.0,8.1),
            (8,6.6,7.8),(13,6.5,7.7),(20,6.0,7.0),(25,5.8,6.6),(31,5.5,6.2),
            (35,4.6,5.2),(38,1.5,1.8),
        )
    rings=[]
    for y,rx,rz in profiles:
        centre_x=VEIN_X+.0005*sin(.06*y)
        centre_z=VEIN_Z+.00055*sin(.11*y)
        ring=[]
        for i in range(64):
            t=2*pi*i/64
            leaflet=0
            if interior:
                # Opposed convex leaflets rise from the sinus wall. Their curved
                # tips are staggered and leave a common central patency slit.
                inner=exp(-((y-(.7+.65*cos(t)))/2.0)**2)
                outer=exp(-((y-(2.2-.72*cos(t)))/2.15)**2)
                leaflet=3.35*inner*max(0,sin(t))**3+3.32*outer*max(0,-sin(t))**3
            ring.append((centre_x+.001*rx*cos(t),.001*y,
                         centre_z+.001*(rz-leaflet)*sin(t)))
        rings.append(ring[::-1] if interior else ring)
    return rings
