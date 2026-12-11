# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
from depth import BANDS, MICRO_SCALE


def n3(a):
    asset=a.ASSET_IRI
    node=lambda name:f"<{asset}#{name}>"
    rows=[a.rdf_header(),
        f'<{asset}> a a:RegisteredMultiscaleCutaway ; a:atlasJob "{a.JOB}" ; a:wallSurface <{a.WALL}> ; '
        f'a:referenceScope "Public synthetic adult dissection, registered in physical metres" ; '
        f'dct:creator "Timothy Charles Holborn" ; dct:rights "{a.RIGHTS}" ; dct:license <{a.LICENSE_IRI}> .']
    for index,iri in enumerate(a.CAVITIES):
        part=("superficial-vein-sinus","tracheobronchial-wall")[index]
        rows.extend((
            f'<{asset}> a:lumenCavity <{iri}> .',
            f'<{iri}> a a:EnclosedCroppedLumen ; a:partOf <{asset}> ; fma:contained_in {node(part)} ; '
            f'a:memberKey "outputs/{a.NAMED_CAVITY_FRAGMENTS[index][1:]}.10d" .',
            f'{node(part)} a a:WallRegion ; a:partOf <{a.WALL}> .',
        ))
    rows.extend((
        f'{node("superficial-vein-sinus")} a:parentCavityId {node("lower-limb-superficial-fascial-reference")} ; '
        f'a:suspendedById {node("saphenous-compartment-fascia")} .',
        f'{node("tracheobronchial-wall")} a:parentCavityId {node("thoracic-reference")} ; '
        f'a:suspendedById {node("hilar-bronchovascular-support")} ; '
        'skos:broadMatch <http://purl.obolibrary.org/obo/UBERON_0002185> .',
        f'{node("front-venous-leaflet")} a a:AttachedValveLeaflet ; a:partOf {node("superficial-vein-sinus")} .',
        f'{node("back-venous-leaflet")} a a:AttachedValveLeaflet ; a:partOf {node("superficial-vein-sinus")} .',
        f'{node("epithelium-tile")} a a:PhysicallyRegisteredMicroscopicReference ; a:partOf {node("tracheobronchial-wall")} ; '
        f'a:physicalMetresPerNativeCoordinateMetre "{MICRO_SCALE}" ; a:memberKey "outputs/microscopy/bronchial-ciliated-epithelium.10d" .',
        f'{node("epithelium-tile")} a:registrationReceipt "outputs/runtime/depth-and-clearance.json" .',
    ))
    for index,(name,lower,upper) in enumerate(BANDS):
        label=node(name)
        rows.append(f'{node("epithelium-tile")} a:radialLayer {label} .')
        limit="outer-wall-surface" if upper is None else str(upper)
        rows.append(f'{label} a a:RadialTissueLayer ; a:layerIndex {index} ; a:inwardDepthMetres "{lower}" ; '
                    f'a:outwardDepthMetres "{limit}" .')
    for key,fma,_,uberon,_ in a.REFERENCES:
        rows.append(f'{node(key)} a:fmaClass <http://purl.org/sig/ont/fma/fma{fma}> ; '
                    f'a:uberonClass <http://purl.obolibrary.org/obo/UBERON_{uberon}> .')
    for key,plane,cavity,label in a.PLANES:
        rows.append(f'{node("section-"+key)} a a:NamedSection ; a:partOf <{asset}> ; '
                    f'a:sectionKey "{key}" ; a:rosterSection "{a.ROSTER_KEYS.get(key,key)}" ; a:displayLabel "{label}" ; a:plane "{",".join(map(a.fmt,plane))}" ; '
                    f'a:sectionLumen <{a.CAVITIES[cavity]}> ; a:memberKey "outputs/sections/{key}.json" .')
    for url,year,label in a.SOURCES:
        rows.append(f'<{asset}> dct:source <{url}> . <{url}> dct:date "{year}" ; dct:description "{label}" .')
    return "\n".join(rows)+"\n"


def species(a):
    sources="\n".join(f"- {year}. {description} <{url}>" for url,year,description in a.SOURCES)
    return a.HEADER+f"""
# Registered multiscale venous and airway cutaways

The adult reference shows two dissected specimens side by side. The position of
the leg-vein sample next to the thoracic airway encodes the teaching layout.
Both remain in physical metres. The bronchial organ-scale model follows the
admitted Wave 61 adult tracheobronchial station geometry. Named lobar origins,
mainstem bifurcation and sampled proximal airway continuity set the anatomical
extent. The left/right coordinate convention is retained from the predecessor.
A selected mucosal specimen registers into the right proximal airway wall.

The superficial venous model depicts an opposed pair of continuous, inward
leaflets with sinus enlargement. The central cleft shows a static patent state.
Sealed crop caps bracket both teaching lumina. No model of flow, breathing,
leaflet cycling or a clinical acquisition is used. The venous fixture describes
adult superficial valve morphology with cohort and individual variation.

The signed radial coordinate uses the two native mucosal and external wall
intersections at the target ray. Physical mucosal depths identify the epithelial
and lamina-propria bands, then deeper teaching wall intervals. The separate
epithelial tile is authored at 1000:1 in a native microscope workspace. Its explicit
scale and origin return every cell and cilium to physical metres. Cell and
ciliary geometry is illustrative at physical length scale, with field of view
and upper visibility limits recorded by the witness. There are no donated
histological samples in this reference.

The retained whole-mesh controls include an exact coronal control. The scoring
coronal plane translates by +8.8 mm along Z, from Z=-7 mm to Z=+1.8 mm. The
active section name records this change and maps to its roster control. In the separate venous specimen, the sagittal and oblique
planes use the same full-source frame and crop wall. The unchanged native
regional anatomy supplies the identities and calibrated fine picks under Rule 9b.

The runtime witness evaluates native triangle rays and conservative camera
clearance, checking correct compartment, registered target extent and wall
interval. It runs over packed anatomy in the local development environment.
Live user-camera events inside the QualiaPortal runtime remain outside this
receipt. Private Sanctuary records, credentials and consent are absent from
this public reference. Clinical navigation and use in patient care are outside
the scope of the demonstration.

## Evidence

{sources}
"""
