# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Wave 68 registered venous and bronchial runtime cutaway and depth measurement."""
from profiles import airway_calls,venous_rings,VEIN_X,VEIN_Z,AIRWAY_NATIVE,PRECEDENT
from crossings import surface_pair_screen
from datetime import datetime,timezone
from hashlib import sha256
from math import cos,pi,sin,sqrt,exp
from pathlib import Path
from shutil import copyfile
from struct import unpack_from
from time import sleep
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict, deque, Counter
from itertools import product
import json,os,subprocess,re,sys

HERE = Path(__file__).resolve().parent
SYNTH = Path(r"C:\github\synth\target-prod\debug\synth.exe")
SYNTH_SHA = "8f482ddbda9bf10644d927b88e6f6a25159f6f4ace2f8bcd087a06382a177e04"
JOB = "RT-CUTAWAYS"
PRODUCER = "w68-p3-rt-cutaways-multiscale"
NS = "https://schema.qualiadb.org/medical-atlas#"
ASSET_IRI = "urn:qualia:anatomy:medical-atlas:runtime:adult-reference:registered-multiscale-organ-to-cellular-cutaway-and-radial-tissue-depth-picking-envelope-skl2:r2"
SLUG = ASSET_IRI.split(":")[-2]
RUN = os.environ.get("CUTAWAY_CANDIDATE", "canonical")
WALL = ASSET_IRI + "#registered-venous-and-bronchial-tissue"
RIGHTS = "Copyright (c) 2026 Timothy Charles Holborn"
LICENSE = "CC BY-NC-ND 4.0"
LICENSE_IRI = "https://creativecommons.org/licenses/by-nc-nd/4.0/"
HEADER = f"# {RIGHTS}\n# {LICENSE} {LICENSE_IRI}\n"
VAULT_FMA = Path(r"C:\github\ontology\biomedical\FMA\fma.q42")
VAULT_UBERON = Path(r"C:\github\ontology\biomedical\uberon\uberon.q42")
NAMED_CAVITY_FRAGMENTS = (
    "#enclosed-venous-valvular-conduit-lumen",
    "#segmental-bronchial-mucosal-airway-lumen",
)
CAVITIES=[ASSET_IRI+part for part in NAMED_CAVITY_FRAGMENTS]
PLANES=(
    ("sagittal-venous-valve-enclosure",(1,0,0,-VEIN_X),0,"Longitudinal sagittal section through the paired venous sinuses and leaflets"),
    ("coronal-z-plus-8p8mm-offset-bronchial-bifurcation",(0,0,1,-.0018),1,"Coronal bronchial bifurcation translated 8.8 mm in the positive Z direction"),
    ("oblique-multiscale-tissue-depth",(.8,.6,0,-(.8*VEIN_X+.6*.0018)),0,"Oblique registered tissue section across both valve attachments"),
)
EXACT_CONTROLS=(
    ("sagittal-venous-valve-enclosure",PLANES[0][1]),
    ("coronal-bronchial-bifurcation",(0,0,1,.007)),
    ("oblique-multiscale-tissue-depth",PLANES[2][1]),
)
ROSTER_KEYS={PLANES[1][0]:"coronal-bronchial-bifurcation"}
ANGLE_DEGREES={PLANES[2][0]:36.869897646}
SECTION_REASONS={
    PLANES[0][0]:"Exact sagittal section through the isolated peripheral venous valves.",
    PLANES[1][0]:"Rule 9a: directed translation +8.8 mm on Z from the exact Z=-7.0 mm plane, retaining the same coronal normal.",
    PLANES[2][0]:"Plane normal tilted 36.8699 degrees from sagittal about Z, crossing the leaflet level and native radial wall.",
}
REFERENCES=(
    ("trachea",7394,"Trachea","0003126","trachea"),
    ("great-saphenous-vein",21376,"Great saphenous vein","0001363","great saphenous vein"),
)
SOURCES=(
    ("https://pubmed.ncbi.nlm.nih.gov/14695589/",2003,"Human cadaveric microvenous valve morphology in the superficial lower limb."),
    ("https://pubmed.ncbi.nlm.nih.gov/21937518/",2011,"Adult great saphenous venous ostial leaflet morphology and anatomical variation."),
    ("https://pmc.ncbi.nlm.nih.gov/articles/PMC5628810/",2017,"Optical coherence tomography of human airway wall layers calibrated against histology."),
    ("https://pmc.ncbi.nlm.nih.gov/articles/PMC9463401/",2022,"Validated human airway wall optical sections provide regional microanatomy context."),
)
OVERLAY_INPUTS = (
    ("source.vibe","vibe","authoring/source.vibe"), ("element.n3","n3","semantics/element.n3"),
    ("element.q42","q42","semantics/element.q42"), (f"{SLUG}.q42","q42",f"semantics/{SLUG}.q42"),
    ("element.shacl.ttl","ttl","semantics/element.shacl.ttl"), ("element.shex","shex","semantics/element.shex"),
    ("partonomy-rules.n3","n3","semantics/partonomy-rules.n3"), ("rights/authorship.n3","n3","rights/authorship.n3"),
    ("manifest.q42.yaml","yaml","manifest.q42.yaml"), ("species.md","md","species.md"),
)
def heartbeat():
    folder = HERE / RUN
    folder.mkdir(parents=True,exist_ok=True)
    (folder/"heartbeat.txt").write_text(HEADER+datetime.now(timezone.utc).isoformat()+"\n",encoding="utf-8")

def package_dir():
    return HERE/RUN

def assemble_vibe(name, keys):
    parts = ",".join(f'{{key: "{key}", mesh: {key}}}' for key in keys)
    return f'let {name} = capability.invoke("hypermedia.manifold.sweep_assembly_profile", {{title: "{name}", parts: [{parts}]}});'

def weld(name, source):
    return f'let {name} = capability.invoke("hypermedia.manifold.realize_instances", {{instances: {{prototype: {source}.mesh, points: [[0,0,0]]}}}});'


def sculpt_vibe(scope=None):
    rows=[HEADER.replace("# ","// "), 'requires [capability("capability.invoke")];']
    if scope in (None,2):
        rows.extend(airway_calls())
    if scope in (None,1):
        rows.extend((
        loft_invoke("venous_abluminal",vibe_sections(venous_rings()),"linear"),
        loft_invoke("venous_luminal",vibe_sections(venous_rings(True)),"linear"),
        assemble_vibe("vein_parts",("venous_abluminal","venous_luminal")),
        weld("vein_wall","vein_parts"),
    ))
    if scope is None:
        rows.extend((assemble_vibe("regions",("vein_wall","bronchial_wall")),weld("wall_mesh","regions")))
    return "\n".join(rows)+"\n"


def seal_invoke(name,lumen_iri,surface,resolution,padding=.004):
    refinement=""
    if surface=="bronchial_wall":
        refinement=", refinement_bounds: [[-0.033,-0.041,-0.007],[0.043,0.049,0.008]]"
    return f"""let {name} = capability.invoke("hypermedia.manifold.seal_sdf_brick_10d", {{
      mesh: {surface}, entity_iri: "{ASSET_IRI}", wall_iri: "{WALL}", lumen_iri: "{lumen_iri}",
      resolution: {resolution}, padding: {padding}, narrow_band_voxels: 4.0{refinement}
}});"""


def compile_mesh(variable, mesh, entity):
    return f'let {variable} = capability.invoke("hypermedia.manifold.compile_10d", {{mesh: {mesh}, entity_iri: "{ASSET_IRI}#{entity}"}});'


def file_bank(rows, entries):
    return "\n".join(rows) + "\nlet mut asset = {files: [\n" + ",\n".join(
        f'{{key: "{key}", resource: {handle}}}' for key,handle in entries.items()
    ) + "\n]};\n"

def preflight(vibe):
    forbidden = r'seal_leaf_assembly_10d|compile_vertebrate_anatomy_10d|import_mesh|fovea_cutter|op\s*:\s*"union"|scale\s*:\s*\[\s*-1'
    if re.search(forbidden,vibe) or re.search(r'anatomy-wave68-[^/"]*\.q42',vibe):
        raise ValueError("Generated Vibe failed native operation and locality preflight")

GEOMETRY_LEAVES=(("anatomy","wall_mesh"),("vein","vein_wall"),("airway","bronchial_wall"))


def cut_vibe(name,source,plane):
    return f"""let {name} = capability.invoke("hypermedia.manifold.configure_interactive_cutaway", {{
    source: {source}, plane_abcd: [{','.join(map(fmt,plane))}]
}});"""


def rig_records():
    return (
        ("registered-cutaway-root",None,.118,0,0),
        ("venous-sagittal-plane",0,.043,0,0),
        ("bronchial-coronal-plane",0,.090,0,0),
        ("oblique-depth-plane",1,.014,.643501109,0),
        (CAVITIES[0],1,.069,0,0),
        (CAVITIES[1],2,.121,0,0),
    )


def rig_vibe():
    joints=[]
    for key,parent,length,swing,twist in rig_records():
        iri=key if key.startswith("urn:") else ASSET_IRI+"#"+key
        anchor=f"parent: {parent}," if parent is not None else ""
        joints.append(f"""{{iri: "{iri}", {anchor} swing_twist_rad: [{swing},{swing},{twist},{twist}],
          solver_regime: 0, cortical_bmd_mg_cm3: 0, trabecular_bv_tv: 0, bone_length_m: {length},
          segment_mass_kg: 0.001, epistemic_tier: 6, observation_method: 0, confidence_q8: 170,
          flags: 0, provenance_assertion_idx: 0}}""")
    return 'let rigged = capability.invoke("hypermedia.kinetics.compile_skl2_rig", {source: sealed.asset, joints: ['+ ",".join(joints) + ']});'


def overlay_vibe(index=None):
    rows=[sculpt_vibe(index if index else None)]
    entries={}
    if index is None:
        for out,mesh in GEOMETRY_LEAVES:
            name="leaf_"+out.replace("-","_")
            rows.append(compile_mesh(name,mesh,out))
            entries[f"{out}.10d"]=name
    elif index == 0:
        rows.append(seal_invoke("sealed",CAVITIES[0],"wall_mesh",56))
        rows.append(rig_vibe())
        entries.update({f"{SLUG}.10d":"rigged.container_10d",f"{SLUG}.sdfb":"sealed.field","controls/full-source.10d":"sealed.asset"})
        for i,(key,plane) in enumerate(EXACT_CONTROLS):
            rows.append(cut_vibe(f"control_{i}","sealed.asset",plane))
            entries[f"controls/{key}.json"]=f"control_{i}.descriptor"
    else:
        cavity=index-1
        source=("vein_wall","bronchial_wall")[cavity]
        slug=NAMED_CAVITY_FRAGMENTS[cavity][1:]
        rows.append(seal_invoke("sealed",CAVITIES[cavity],source,48))
        entries.update({f"{slug}.10d":"sealed.asset",f"{slug}.sdfb":"sealed.field"})
        for i,(key,plane,which,_) in enumerate(PLANES):
            if which==cavity:
                rows.append(cut_vibe(f"cut_{i}","sealed.asset",plane))
                entries[f"sections/{key}.json"]=f"cut_{i}.descriptor"
    return file_bank(rows,entries),entries


def run_native_source(folder,vibe):
    write_text(folder/"source.vibe",vibe)
    preflight((folder/"source.vibe").read_text(encoding="utf-8"))
    hmc = folder/"source-leaf.hmc"
    if not hmc.exists():
        native(folder,["produce","--profile","files","--quality-profile","production16",
            "--source",folder/"source.vibe","--out",hmc,"--export-dir",folder/"export"],
            folder/"produce.log")
    return folder/"export"

def probe():
    folder=package_dir()/"geometry"
    export=run_native_source(folder,overlay_vibe()[0])
    for key,_ in GEOMETRY_LEAVES:
        leaf=export/f"{key}.10d"
        if not (folder/f"{key}-preview").exists():
            native(folder,["preview","--asset",leaf,"--out",folder/f"{key}-preview"],
                 folder/f"{key}-preview.log",gpu=True)


def sha(path):
    return sha256(Path(path).read_bytes()).hexdigest()

def pin(path, expected=None):
    actual = sha(path)
    if expected and actual != expected:
        raise SystemExit(f"digest mismatch {path}\n expected {expected}\n actual   {actual}")
    return {"path": Path(path).as_posix(), "sha256": actual, "bytes": Path(path).stat().st_size}

def write_text(path, text, overwrite=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        prior = path.read_text(encoding="utf-8")
        if prior != text and not overwrite:
            raise SystemExit(f"refusing to overwrite differing {path}")
        if prior == text:
            return pin(path)
    path.write_text(text, encoding="utf-8", newline="\n")
    return pin(path)

def write_json(path, doc, overwrite=False):
    return write_text(path, json.dumps(doc, indent=2, ensure_ascii=False) + "\n", overwrite=overwrite)

def fmt(value):
    text = f"{value:.9f}".rstrip("0").rstrip(".")
    if text == "-0":
        return "0"
    return text

def vibe_sections(rings):
    rows = []
    for ring_pts in rings:
        body = ",".join("[" + ",".join(fmt(axis) for axis in point) + "]" for point in ring_pts)
        rows.append("[" + body + "]")
    return ",\n".join(rows)

def loft_invoke(name, sections, interpolation="cubic",caps=True,samples=2):
    return f"""let {name} = capability.invoke("hypermedia.manifold.loft", {{
    sections: [
{sections}
    ],
    interpolation: "{interpolation}",
    samples: {samples},
    caps: {str(caps).lower()}
}});"""

def difference_invoke(name, a, b):
    return f"""let {name} = capability.invoke("hypermedia.manifold.boolean_3d", {{
    a: {a}, b: {b}, op: "difference"
}});"""

def identity_from_10d(path):
    data = Path(path).read_bytes()
    if data[:6] != b"10d\0\2\0":
        raise SystemExit(f"not a v2 10d: {path}")
    table, count = unpack_from("<II", data, 56)
    sections = {}
    for j in range(count):
        row = table + 24 * j
        kind = data[row]
        offset, size = unpack_from("<II", data, row + 4)
        sections[kind] = data[offset : offset + size]
    mid = sections.get(15, b"")
    fields = {}
    for j in range(112, len(mid), 48):
        kind = unpack_from("<H", mid, j + 8)[0]
        section = unpack_from("<I", mid, j + 20)[0]
        offset, size = unpack_from("<QQ", mid, j + 28)
        fields.setdefault(kind, []).append(sections.get(section, b"")[offset : offset + size])
    holo = fields.get(0x306, [b""])[0]
    sdfb = fields.get(0x307, [b""])[0]
    cbld = fields.get(0x305, [b""])[0]
    mesh = sections.get(1, b"")
    mesh_vertices = unpack_from("<I", mesh, 4)[0] if len(mesh) >= 12 else 0
    mesh_triangles = unpack_from("<I", mesh, 8)[0] if len(mesh) >= 12 else 0
    blob = data
    return {
        "sha256": sha256(data).hexdigest(),
        "archetype_entity_id": mid[16:32].hex() if len(mid) >= 32 else None,
        "bytes": len(data),
        "typed": {f"0x{kind:03x}": len(payloads) for kind, payloads in sorted(fields.items())},
        "section_types": {f"0x{kind:02x}": len(payload) for kind, payload in sorted(sections.items())},
        "has_sdfb": 0x307 in fields or 24 in sections,
        "has_holo": 0x306 in fields and holo[:4] == b"HOLO",
        "has_cbld": 0x305 in fields,
        "has_aref": 0x301 in fields,
        "has_iovr": 0x302 in fields,
        "has_inst": 0x303 in fields,
        "has_skl2": 0x10 in sections,
        "holo_magic": holo[:4].decode("ascii", errors="replace") if holo else None,
        "sdfb_magic": sdfb[:4].decode("ascii", errors="replace") if sdfb else (
            sections.get(24, b"")[:4].decode("ascii", errors="replace") if 24 in sections else None
        ),
        "cbld_magic": cbld[:4].decode("ascii", errors="replace") if cbld else None,
        "inline_mesh": 1 in sections,
        "mesh_vertex_count": mesh_vertices,
        "mesh_triangle_count": mesh_triangles,
    }

def gpu_busy(text):
    lowered = (text or "").lower()
    return any(
        token in lowered
        for token in (
            "gpu busy",
            "gpu is busy",
            "device busy",
            "resource busy",
            "slot busy",
            "in use by another",
            "vk_error_device_lost",
            "vk_not_ready",
            "failed to create device",
            "queue is busy",
        )
    )

def native(cwd, args, log=None, timeout=3600, check=True, gpu=False):
    heartbeat()
    if sha(SYNTH) != SYNTH_SHA:
        raise SystemExit("synth.exe digest is not 0.0.41.21")
    env = os.environ.copy()
    env["SYNTH_INPUT_ROOT"] = r"C:\github"
    env["SYNTH_OUTPUT_ROOT"] = str(HERE)
    command = [str(SYNTH), *map(str, args)]
    delays = (0, 120, 180) if gpu else (0,)
    last = None
    for attempt, delay in enumerate(delays):
        heartbeat()
        if delay:
            sleep(delay)
        if log is None:
            result = subprocess.run(
                command, cwd=cwd, env=env, timeout=timeout, capture_output=True, encoding="utf-8"
            )
            text = (result.stdout or "") + "\n" + (result.stderr or "")
        else:
            log.parent.mkdir(parents=True, exist_ok=True)
            mode = "wb" if attempt == 0 else "ab"
            with log.open(mode) as handle:
                if attempt:
                    handle.write(f"\n--- GPU retry after {delay}s ---\n".encode("utf-8"))
                result = subprocess.run(
                    command, cwd=cwd, env=env, timeout=timeout, stdout=handle, stderr=subprocess.STDOUT
                )
            text = log.read_text(encoding="utf-8", errors="replace") if result.returncode else ""
        last = result
        if result.returncode == 0:
            return result
        if not gpu or not gpu_busy(text) or attempt == len(delays) - 1:
            if check:
                raise subprocess.CalledProcessError(result.returncode, command, output=text)
            return result
    return last

def vault_po(vault, iri):
    query = f"SELECT ?p ?o WHERE {{ <{iri}> ?p ?o }}"
    raw = native(HERE, ["sparql", "--vault", vault, "--query", query, "--format", "json", "--limit", "24"])
    facts = json.loads(raw.stdout)
    bindings = facts.get("bindings", [])
    labels = []
    for row in bindings:
        pred = str(row.get("?p", ""))
        obj = str(row.get("?o", "")).removesuffix("@en")
        if (
            pred.endswith("#label")
            or pred.endswith("/label")
            or pred.endswith("preferred_name")
            or pred.endswith("synonym")
            or pred.endswith("hasExactSynonym")
        ):
            labels.append(obj)
    return {
        "vault": pin(vault),
        "iri": iri,
        "predicateObjectKeys": ["?p", "?o"],
        "returned": facts.get("returned", len(bindings)),
        "labels": labels,
        "sample": bindings[:6],
    }
if __name__ == '__main__' and '--probe' in sys.argv:
    probe()

def read_label(vault, iri, label):
    query = ("SELECT ?p ?label WHERE { "
             f"<{iri}> ?p ?label }}")
    result = native(HERE,["sparql","--vault",vault,"--query",query,"--format","json","--limit",180])
    bindings = json.loads(result.stdout).get("bindings",[])
    labels = [str(row["?label"]).removesuffix("@en") for row in bindings
              if str(row.get("?p","")).endswith(("#label","preferred_name","hasExactSynonym"))]
    if label.casefold() not in {x.casefold() for x in labels}:
        raise ValueError(f"Missing {label} at {iri}: {labels}")
    return {"vault":pin(vault),"iri":iri,"requiredLabel":label,"returnedLabels":labels}

def confirm_identity():
    return [read_label(vault,iri,label) for key,fma,fl,uberon,ul in REFERENCES
            for vault,iri,label in (
                (VAULT_FMA,f"http://purl.org/sig/ont/fma/fma{fma}",fl),
                (VAULT_UBERON,f"http://purl.obolibrary.org/obo/UBERON_{uberon}",ul),
            )]

def rdf_header():
    return HEADER + f"""@prefix a: <{NS}> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix fma: <http://purl.org/sig/ont/fma/> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
"""

def overlay_n3():
    import semantics
    return semantics.n3(sys.modules[__name__])


def overlay_shacl():
    return rdf_header()+"""@prefix sh: <http://www.w3.org/ns/shacl#> .
a:RegisteredMultiscaleCutawayShape a sh:NodeShape ; sh:targetClass a:RegisteredMultiscaleCutaway ;
    sh:property a:TwoCavityProperty .
a:TwoCavityProperty a sh:PropertyShape ; sh:path a:lumenCavity ; sh:minCount 2 ; sh:maxCount 2 ; sh:nodeKind sh:IRI .
a:RadialTileShape a sh:NodeShape ; sh:targetClass a:PhysicallyRegisteredMicroscopicReference ;
    sh:property a:DepthLayerProperty .
a:DepthLayerProperty a sh:PropertyShape ; sh:path a:radialLayer ; sh:minCount 4 ; sh:maxCount 4 ; sh:nodeKind sh:IRI .
a:NamedSectionShape a sh:NodeShape ; sh:targetClass a:NamedSection ; sh:property a:SelectedLumenProperty .
a:SelectedLumenProperty a sh:PropertyShape ; sh:path a:sectionLumen ; sh:minCount 1 ; sh:maxCount 1 ; sh:nodeKind sh:IRI .
"""


def overlay_shex():
    return HEADER+f'''PREFIX a: <{NS}>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
<RegisteredCutaway> {{ a:lumenCavity IRI {{2}} }}
<RadialTile> {{ a:radialLayer IRI {{4}} }}
<Section> {{ a:sectionKey xsd:string ; a:sectionLumen IRI }}
'''

def overlay_rules():
    return rdf_header()+'''{ ?part a:partOf ?parent . ?parent a:partOf ?ancestor . }
=> { ?part a:partOf ?ancestor . } .
{ ?start a:directlyDrainsTo ?middle . ?middle a:directlyDrainsTo ?end . }
=> { ?start a:drainsToward ?end . } .
{ ?start a:directlyDrainsTo ?middle . ?middle a:drainsToward ?end . }
=> { ?start a:drainsToward ?end . } .
'''

def overlay_authorship():
    return rdf_header()+f'<{ASSET_IRI}> dct:creator "Timothy Charles Holborn" ; dct:rights "{RIGHTS}" ; dct:license <{LICENSE_IRI}> .\n'

def overlay_manifest():
    sections = []
    for name,plane,cavity,label in PLANES:
        sections.extend([f"  - key: {name}",f"    rosterSection: {ROSTER_KEYS.get(name,name)}",f"    displayLabel: {label}",
                         f"    plane: [{','.join(map(fmt,plane))}]",f"    offsetM: {fmt(plane[3])}",
                         f"    angleDegrees: {ANGLE_DEGREES.get(name,0)}",f"    reason: {SECTION_REASONS[name]}",
                         f'    cavity: "{CAVITIES[cavity]}"'])
    return HEADER+f"""schema: yaml-ld-q42/v2
assetId: "{ASSET_IRI}"
asset_id: "{ASSET_IRI}"
jobId: {JOB}
type: RegisteredMultiscaleCutaway
status: engineering-candidate
qualityProfile: production16
frame:
  unit: metre
  axes: [anatomical left, superior, anterior]
referenceScope: Public synthetic adult dissection comparison
physics:
  registeredMetres: true
  microscopeLocalMetresToPhysicalMetres: 0.001
  cameraClearance: outputs/runtime/depth-and-clearance.json
asset:
  geometry: {SLUG}.10d
  field: {SLUG}.sdfb
  semantics: semantics/element.q42
hmc:
  geometry: outputs/{SLUG}.10d
  field: outputs/{SLUG}.sdfb
  semanticVault: outputs/semantics/{SLUG}.q42
  sections: outputs/sections
sections:
{chr(10).join(sections)}
strata:
  L0: Signed distance to the venous and bronchial wall and lumen interfaces
  L1: SKL2 registered cutaway axes and clearance reference hierarchy
  L2: Static cropped lumina and tissue walls
  L3: No molecular kinetics in geometric teaching model
  L4: Registered bronchial mucosa and illustrative ciliated cells
  L5: Public reference specimens in comparison layout
  L6: L6QuantumPhysics
  L6QuantumPhysics: Outside geometric teaching scope
rights:
  copyright: {RIGHTS}
  license: {LICENSE}
  licenseIri: {LICENSE_IRI}
"""

def overlay_species():
    import semantics
    return semantics.species(sys.modules[__name__])


def sparql_read(folder,vault,query):
    native_result = native(folder,["sparql","--vault",vault,"--query",query,"--format","json","--limit",1000])
    result = json.loads(native_result.stdout)
    return result.get("bindings",[])

def prepare_overlay(ontology):
    folder = package_dir()
    docs = {
        "source.vibe":overlay_vibe()[0],
        "element.n3":overlay_n3(),"element.shacl.ttl":overlay_shacl(),"element.shex":overlay_shex(),
        "partonomy-rules.n3":overlay_rules(),"authorship.n3":overlay_authorship(),
        "rights/authorship.n3":overlay_authorship(),"manifest.q42.yaml":overlay_manifest(),
        "species.md":overlay_species(),
    }
    for name,doc in docs.items():
        write_text(folder/name,doc)
    write_json(folder/"source-register.json",{
        "copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
        "synth":pin(SYNTH),"ontologyReadback":ontology,
        "evidence":[{"url":url,"year":year} for url,year,_ in SOURCES],
        "anatomySources":[
            {"asset":pin(AIRWAY_NATIVE),"source":pin(PRECEDENT/"author.py"),
             "use":"Same Wave 61 station data and native loft/closed-cavity construction. Organ coordinates retained."},
            {"asset":pin(HERE.parent.parent/"anatomy-wave67/fetal-late-ga28-ga40-r2/author.py"),
             "use":"Native deterministic section packaging and registered geometry verification pattern."},
        ],
        "clinicalEvidenceScope":"Public synthetic general adult reference. No Sanctuary records or histological specimen data.",
    })
    p,f,l = f"<{NS}sectionKey>",f"<{NS}sectionLumen>",f"<{NS}plane>"
    query = f"SELECT ?section ?name ?lumen ?plane WHERE {{ ?section {p} ?name . ?section {f} ?lumen . ?section {l} ?plane . }}"
    vaults = []
    triple_query = "SELECT ?s ?p ?o WHERE { ?s ?p ?o }"
    for base in ("element",SLUG):
        vault = folder/f"{base}.q42"
        if not vault.exists():
            native(folder,["compile","--source",folder/"element.n3","--out",vault,"--format","n3"],
                   folder/f"{base}-compile.log")
        sections = sparql_read(folder,vault,query)
        assert sorted((row["?name"],row["?lumen"].strip("<>")) for row in sections) == sorted(
            (name,CAVITIES[cavity]) for name,_,cavity,_ in PLANES), sections
        vaults.append({"vault":pin(vault),"sections":sections,
                       "tripleReadback":sparql_read(folder,vault,triple_query)})
    graphs = [sorted(json.dumps(row,sort_keys=True) for row in v["tripleReadback"]) for v in vaults]
    assert graphs[0] == graphs[1], (len(graphs[0]),len(graphs[1]))
    write_json(folder/"semantic-parity.json",{
        "copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
        "parity":True,"tripleCount":len(graphs[0]),"byteEqual":sha(folder/"element.q42")==sha(folder/f"{SLUG}.q42"),
        "namedSectionQuery":query,"graphs":vaults,
    })

def phase_folder(index):
    return package_dir()/("fields-full","fields-vein","fields-air")[index]


def split_pass(index):
    folder = phase_folder(index)
    vibe,entries = overlay_vibe(index)
    export = folder/"export" if (folder/"source-leaf.hmc").exists() else run_native_source(folder,vibe)
    output=[]
    for key in entries:
        local=export/key
        if not local.exists() and key==f"sections/{PLANES[1][0]}.json":
            local=export/"sections/coronal-bronchial-bifurcation.json"
        if not local.exists() and key=="controls/coronal-bronchial-bifurcation.json":
            local=export/"controls/coronal-bronchial-bifurcation-exact.json"
        if key=="controls/coronal-bronchial-bifurcation.json":
            from tissue_mask import action as make_action
            visible=folder/"coronal-tissue-only.json"
            packet=make_action(local)
            write_json(visible,{"copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,**packet})
            output.append(("retained/coronal-raw-archival","json",
                "authoring/diagnostics/coronal-bronchial-bifurcation-native-unfiltered.json",local))
            output.append((f"retained/{key}","json",key,visible))
        else:
            output.append((f"retained/{key}",Path(key).suffix[1:],key,local))
    return output

def microscope_pass():
    from depth import microscope_geometry
    folder=package_dir()/"microscope"
    vibe,entries=microscope_geometry(sys.modules[__name__])
    export=run_native_source(folder,vibe)
    return [(f"retained/{key}","10d",key,export/key) for key in entries]


def produce_overlay():
    from runtime_witness import witness
    folder=package_dir()
    hmc=folder/f"{SLUG}.hmc"
    export=folder/"export"
    leaf,field=export/f"{SLUG}.10d",export/f"{SLUG}.sdfb"
    if hmc.is_file():
        return identity_from_10d(leaf),leaf,field,hmc
    for i in range(3):
        phase_folder(i).mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs=[pool.submit(split_pass,i) for i in range(3)]
        microscopic=microscope_pass()
        retained=[row for job in jobs for row in job.result()]
    retained.extend(microscopic)
    # The receipts bind the actual field sources before repacking the same bytes.
    runtime_path=folder/"depth-and-clearance.json"
    body_source=phase_folder(0)/"export"/f"{SLUG}.10d"
    if runtime_path.exists():
        report=json.loads(runtime_path.read_text(encoding="utf-8"))
        assert report["pass"]
        for key,source in (("inputLeaf",AIRWAY_NATIVE),("cellularLeaf",microscopic[0][3]),("organPrimary",body_source)):
            assert report[key]==pin(source),(key,report[key],pin(source))
    else:
        write_json(runtime_path,witness(sys.modules[__name__],AIRWAY_NATIVE,microscopic[0][3],body_source))
    bindings=[(filename,kind,key,folder/filename) for filename,kind,key in OVERLAY_INPUTS]
    bindings.extend(retained)
    bindings.extend((
        ("retained-runtime","json","runtime/depth-and-clearance.json",runtime_path),
        ("runtime-witness-source","text","authoring/runtime_witness.py",HERE/"runtime_witness.py"),
        ("depth-source","text","authoring/depth.py",HERE/"depth.py"),
        ("shape-proof-source","text","authoring/physical_proof.py",HERE/"physical_proof.py"),
        ("field-wall-gate","text","authoring/field_wall_gate.py",HERE/"field_wall_gate.py"),
        ("diagnostic-tissue-mask","text","authoring/tissue_mask.py",HERE/"tissue_mask.py"),
        ("venous-cast","10d","views/valve-lumen-reverse-form.10d",HERE/"vein-cast-view/export/valve-lumen-reverse-form.10d"),
        ("raw-register","10d","references/direct-organ-registration.10d",HERE/"assembly-direct/export/anatomy.10d"),
        ("admitted-airway","10d","references/admitted-wave61-airway.10d",AIRWAY_NATIVE),
        ("microscope-source","vibe","authoring/microscope.vibe",folder/"microscope/source.vibe"),
    ))
    for i in range(3):
        source=phase_folder(i)/"source.vibe"
        bindings.append((f"section-source-{i}.vibe","vibe",f"authoring/section-source-{i}.vibe",source))
    rows=[f'{{key: "{key}", kind: "{kind}", input: "{input_key}"}}' for input_key,kind,key,_ in bindings]
    pack=folder/"repack.vibe"
    write_text(pack,HEADER.replace("# ","// ")+"let mut asset = {files: [\n"+",\n".join(rows)+"\n]};\n")
    preflight(pack.read_text(encoding="utf-8"))
    args=["produce","--profile","files","--quality-profile","production16","--source",pack,"--out",hmc,
          "--export-dir",export,"--present",folder/f"{SLUG}.html"]
    for key,kind,source in dict.fromkeys((key,kind,source) for key,kind,_,source in bindings):
        args+=["--input",key,kind,source]
    native(folder,args,folder/"repack.log")
    return identity_from_10d(leaf),leaf,field,hmc



def mesh_sections(path):
    """Read canonical quantized vertices and the native index buffer."""
    data = path.read_bytes()
    table, count = unpack_from("<II",data,56)
    start, length = next(
        unpack_from("<II", data, table+24*i+4) for i in range(count)
        if data[table+24*i] == 1
    )
    mesh = data[start:start+length]
    flags, verts, tris = unpack_from("<H2xII",mesh,0)
    positions = [unpack_from("<3H",mesh,40+6*i) for i in range(verts)]
    face_format = "<3H" if flags & 1 else "<3I"
    width = 6 if flags & 1 else 12
    faces = [unpack_from(face_format,mesh,40+6*verts+width*j) for j in range(tris)]
    mins = unpack_from("<3f",mesh,12)
    maxs = unpack_from("<3f",mesh,24)
    return positions, faces, mins, maxs

def reopen_overlay():
    heartbeat()
    folder = package_dir()
    hmc = folder / f"{SLUG}.hmc"
    strict = folder / "strict" / f"{SLUG}.hmc"
    export = folder / "strict" / "export"
    present = folder / "strict" / f"{SLUG}.html"
    strict.parent.mkdir(exist_ok=True)
    if not strict.exists():
        if export.exists() or present.exists():
            raise SystemExit(f"create-only refuse {strict} or {export} or {present}")
        native(
            folder,
            ["produce", "--reopen", hmc, "--out", strict, "--export-dir", export, "--present", present],
            folder / f"{RUN}-reopen.log",
            timeout=1800,
            gpu=True,
        )
    return sha(hmc) == sha(strict), strict

def preview_overlay():
    heartbeat()
    folder = package_dir()
    out = folder / "preview"
    leaf = folder / "export" / f"{SLUG}.10d"
    if out.exists():
        return out
    native(
        folder,
        [
            "preview",
            "--asset",
            leaf,
            "--out",
            out,
            "--hmc",
            folder / f"{SLUG}.hmc",
            "--asset-key",
            f"outputs/{SLUG}.10d",
        ],
        folder / f"{RUN}-preview.log",
        timeout=900,
        gpu=True,
    )
    return out

def verify_overlay():
    folder = package_dir()
    log = folder / f"{RUN}-verify.log"
    native(folder, ["verify-outputs", folder / "export"], log, timeout=180)
    assert json.loads(log.read_text(encoding="utf-8"))["overall_technical_status"]=="pass"
    return log

def validate_overlay(leaf):
    run=package_dir()
    model_inputs = {
        "height_or_length_m": (sum(abs(v) for v in [mesh_sections(leaf)[2][1],mesh_sections(leaf)[3][1]]), "Derived"),
        "body_mass_kg": ("Unmeasured in the dissection reference", "ModelAssumption"),
        "cortical_bmd_g_cm3": ("Unmeasured in the gross geometry reference", "ModelAssumption"),
        "kinematic_solver_regime": ("SKL2 section orientations and microscope registration constraints", "ModelAssumption"),
        "joint_swing_twist_limits": ([j["swingTwistRadians"] for j in rig_children(leaf)], "Derived"),
        "musculotendon_actuation_pathways": ("Unmeasured excitation and contraction timing", "ModelAssumption"),
        "multiscale_strata_l0_l6": (["L0","L1","L2","L3","L4","L5","L6QuantumPhysics"], "Derived"),
    }
    payload = {
        "subject_class":"HumanAnatomy",
        "asset_10d_path":str(run/"export"/f"{SLUG}.10d"),
        "fields":[{"name":name,"value":value,"claim_basis":basis}
                  for name,(value,basis) in model_inputs.items()],
        "data_ttl":(run/"element.n3").read_text(encoding="utf-8"),
        "shapes_ttl":(run/"element.shacl.ttl").read_text(encoding="utf-8"),
    }
    write_json(run/"parameter-ledger.json",{"copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,"subjectClass":"HumanAnatomy","fields":payload["fields"],"measuredGeometry":identity_from_10d(leaf),"unknowns":["Donor-specific mass", "Mineral density", "Tissue mechanics and live patient camera navigation"]})
    requests = [
        {"jsonrpc":"2.0","id":1,"method":"initialize","params":{
            "protocolVersion":"2025-03-26","capabilities":{},
            "clientInfo":{"name":"wave67-late-fetal-maturation-author","version":"1"}}},
        {"jsonrpc":"2.0","method":"notifications/initialized"},
        {"jsonrpc":"2.0","id":2,"method":"tools/call","params":{
            "name":"synth_validate_model","arguments":payload}},
    ]
    if sha(SYNTH) != SYNTH_SHA:
        raise RuntimeError("Pinned Synth executable digest changed")
    env = dict(os.environ, SYNTH_INPUT_ROOT=r"C:\github", SYNTH_OUTPUT_ROOT=str(HERE))
    result = subprocess.run([str(SYNTH),"mcp"],cwd=HERE,env=env,
                            input="\n".join(map(json.dumps,requests))+"\n",
                            capture_output=True,encoding="utf-8",timeout=180)
    (run/"validate.log").write_text(result.stdout+"\n"+result.stderr,encoding="utf-8")
    if result.returncode:
        raise RuntimeError(f"Pinned Synth validation failed, see {run/'validate.log'}")
    messages = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
    response = next(message for message in messages if message.get("id") == 2)
    if response.get("error") or response["result"].get("isError"):
        raise RuntimeError(f"Pinned Synth model validation error: {response}")
    content = response["result"].get("structuredContent")
    if content is None:
        content = json.loads(response["result"]["content"][0]["text"])
    if content.get("status") != "pass":
        raise RuntimeError(f"Pinned Synth model validation did not pass, see {run/'validate.log'}")
    assert content["shacl_extension_validation"]["conforms"],content
    receipt=run/"native-model-validation.json"
    write_json(receipt,content,overwrite=True)
    return receipt

def cut_contours(surface, plane, all_areas=False, keep_polygon=False):
    """Measure closed cavity contours in the native triangle surface."""
    pivot = max(range(3), key=lambda axis: abs(plane[axis]))
    axes = [axis for axis in range(3) if axis != pivot]
    graph = defaultdict(set)
    for triangle in surface:
        values = [sum(p[i]*plane[i] for i in range(3)) + plane[3] for p in triangle]
        hits = set()
        for i in range(3):
            j = (i + 1) % 3
            if (values[i] < 0) == (values[j] < 0):
                continue
            t = values[i] / (values[i] - values[j])
            hits.add(tuple(round((triangle[i][axis] + t*(triangle[j][axis] - triangle[i][axis])) * 1e8)
                           for axis in axes))
        if len(hits) == 2:
            first, second = hits
            graph[first].add(second)
            graph[second].add(first)
    remaining = set(graph)
    loops = []
    open_vertices = sum(len(neighbors) != 2 for neighbors in graph.values())
    while remaining:
        first = min(remaining)
        stack, component = [first], {first}
        while stack:
            point = stack.pop()
            unseen = graph[point] - component
            component.update(unseen)
            stack.extend(unseen)
        remaining.difference_update(component)
        if len(component) < 3 or any(len(graph[point]) != 2 for point in component):
            continue
        points, visited = [first], {first}
        previous, point = first, min(graph[first])
        while point not in visited:
            points.append(point)
            visited.add(point)
            following, = graph[point] - {previous}
            previous, point = point, following
        if point != first or visited != component:
            raise ValueError("Closed mesh section failed to trace a simple polygon")
        pairs = list(zip(points, points[1:] + points[:1]))
        moments = [(a[0]*b[1]-a[1]*b[0], a, b) for a, b in pairs]
        twice_area = sum(c for c, _, _ in moments)
        if abs(twice_area) < 1:
            continue
        xyz = [0.0, 0.0, 0.0]
        for k, axis in enumerate(axes):
            xyz[axis] = sum(c*(a[k]+b[k]) for c, a, b in moments) * 1e-8 / (3*twice_area)
        xyz[pivot] = -(plane[3] + sum(plane[axis]*xyz[axis] for axis in axes)) / plane[pivot]
        area = abs(twice_area) * 0.5 * 1e-10 / abs(plane[pivot])
        detail={"centroidM":xyz,"areaMm2":area}
        if keep_polygon:
            detail["polygonOnPlaneM"]=[tuple(value*1e-8 for value in p) for p in points]
        loops.append((points,detail))

    def contains(polygon, point):
        x, y = point
        inside = False
        for p, q in zip(polygon, polygon[1:] + polygon[:1]):
            if (p[1] > y) != (q[1] > y):
                inside ^= x < p[0] + (q[0] - p[0]) * (y - p[1]) / (q[1] - p[1])
        return inside

    cavities = [meta for polygon, meta in loops
                if sum(contains(outer, polygon[0]) for outer, other in loops
                       if other["areaMm2"] > meta["areaMm2"]) % 2]
    report={"openVertices":open_vertices,"wallAndCavityContourCount":len(loops),"cavities":cavities}
    if all_areas:
        report["allContourAreasMm2"]=[meta["areaMm2"] for _,meta in loops]
    return report
def cavity_iri_gate(leaf, run):
    folder = package_dir()
    string_bytes = section_bytes(leaf,8)
    assert string_bytes.startswith(b"CBLD"), "Missing canonical semantic string table"
    iri_hits = {iri:iri.encode("utf-8") in string_bytes for iri in CAVITIES}
    sections = []
    for name,plane,index,label in PLANES:
        path = folder/"export"/"sections"/f"{name}.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        source = folder/"export"/f"{NAMED_CAVITY_FRAGMENTS[index][1:]}.10d"
        wall_count = doc.get("cut_wall_triangles",0)
        lumen_count = doc.get("lumen_triangles",0)
        picks = [group for group in doc["pick_groups"] if group["surface_region"] == 2]
        sections.append({
            "key":name,"path":path.as_posix(),"displayLabel":label,"plane_abcd":doc["plane_abcd"],
            "offsetM":plane[3],"angleDegrees":ANGLE_DEGREES.get(name,0),"reason":SECTION_REASONS[name],
            "rosterSection":ROSTER_KEYS.get(name,name),"axisTranslationM":.0088 if name in ROSTER_KEYS else 0,
            "expectedLumenIri":CAVITIES[index],"source":pin(source),"sourceShaBound":doc["source_sha256"] == sha(source),
            "wall_triangles":wall_count,"lumen_triangles":lumen_count,"lumenPicks":picks,
            "pass":wall_count>=200 and lumen_count>=350 and len(picks)==1
                   and picks[0]["iri"]==CAVITIES[index] and doc["source_sha256"]==sha(source)
                   and all(abs(x-y)<1e-8 for x,y in zip(plane,doc["plane_abcd"])),
        })
    return {"primary10dFullIris":iri_hits,"sections":sections,
            "pass":all(iri_hits.values()) and all(s["pass"] for s in sections)}

def mesh_surface(path):
    quantized,faces,lo,hi = mesh_sections(path)
    points = [tuple(a+(b-a)*q/65535 for q,a,b in zip(p,lo,hi)) for p in quantized]
    return [tuple(points[i] for i in tri) for tri in faces]

def topology_probe(path):
    vertices,faces,lo,hi = mesh_sections(path)
    counts = Counter()
    signs = Counter()
    adjacent = defaultdict(set)
    degenerate = 0
    for f in faces:
        triangle = [vertices[i] for i in f]
        if len(set(triangle))<3:
            degenerate += 1
            continue
        for a,b in zip(triangle,triangle[1:]+triangle[:1]):
            edge = tuple(sorted((a,b)))
            counts[edge] += 1
            signs[edge] += 1 if a<b else -1
            adjacent[a].add(b)
            adjacent[b].add(a)
    unseen = set(adjacent)
    components = []
    lookup = {}
    while unseen:
        root = unseen.pop()
        stack = [root]
        component = [root]
        index = len(components)
        lookup[root] = index
        while stack:
            point=stack.pop()
            fresh = adjacent[point]&unseen
            stack.extend(fresh)
            component.extend(fresh)
            lookup.update((p,index) for p in fresh)
            unseen.difference_update(fresh)
        bounds = [[lo[a]+(hi[a]-lo[a])*func(q[a] for q in component)/65535 for a in range(3)]
                  for func in (min,max)]
        components.append({"vertices":len(component),"boundsM":bounds,"signedVolumeMm3":0.0,
                           "openEdges":0,"nonmanifoldEdges":0,"windingDefects":0})
    for (a,b),count in counts.items():
        comp = components[lookup[a]]
        comp["openEdges"] += count==1
        comp["nonmanifoldEdges"] += count>2
        comp["windingDefects"] += signs[(a,b)]!=0
    for a,b,c in mesh_surface(path):
        q = tuple(round((v-u)*65535/(w-u)) for v,u,w in zip(a,lo,hi))
        cross = (b[1]*c[2]-b[2]*c[1], b[2]*c[0]-b[0]*c[2], b[0]*c[1]-b[1]*c[0])
        components[lookup[q]]["signedVolumeMm3"] += 1e9*sum(x*y for x,y in zip(a,cross))/6
    negative = sum(c["signedVolumeMm3"]<0 for c in components)
    strict = len(components)==9 and negative==3 and degenerate==0 and all(
        not(c["openEdges"] or c["nonmanifoldEdges"] or c["windingDefects"]) for c in components)
    return {"triangles":len(faces),"degenerateTriangles":degenerate,"components":components,
            "negativeComponents":negative,"pass":strict}


FIELD_LANDMARKS=(
    (
        (("distal-crop",(-81,-22,2)),("caudal-sinus",(-81,-7,2)),("leaflet-cleft",(-81,1,2)),
         ("cranial-sinus",(-81,8,2)),("proximal-crop",(-81,24,2))),
        (("anterior-valve-tissue",(-81,1,5.8)),("posterior-valve-tissue",(-81,2.5,-2.0)),
         ("caudal-venous-wall",(-81,-18,7.2))),
    ),
    (
        (("distal-trachea",(.5,32,0)),("tracheal-vestibule",(0,12,0)),("carina",(0,-.5,0)),
         ("right-mainstem",(-20,-19.5,-1.6)),("right-lobar-origin",(-30,-29,-2.4)),
         ("left-mainstem",(24,-14.6,-2.3)),("left-lobar-origin",(43,-26,-4.4))),
        (("right-mucosal-wall",(-30,-29,4.2)),("tracheal-anterior-wall",(0,24,9.8)),("posterior-tracheal-wall",(0,24,-10.4))),
    ),
)


def decode_field(field):
    raw=field.read_bytes()
    version,encoding,count=unpack_from("<HBxI",raw,4)
    assert raw[:4]==b"SDFB" and version in (2,3) and encoding==1
    origin=unpack_from("<3f",raw,12)
    spacing=unpack_from("<3f",raw,24)
    scale=unpack_from("<f",raw,36)[0]
    size=tuple(8*n for n in unpack_from("<3I",raw,40))
    stride=(len(raw)-64)//count
    levels=defaultdict(dict)
    for i in range(count):
        start=64+i*stride
        x,y,z,level=unpack_from("<IIIB",raw,start)
        for j,val in enumerate(unpack_from("<512h",raw,start+64)):
            occupied=bool(raw[start+1088+j//8] & (1 << (j%8)))
            value=val*scale if val else (-scale/4 if occupied else scale/4)
            levels[level][(x*8+j%8,y*8+j//8%8,z*8+j//64)]=value
    top=max(levels)
    factor=2**top
    spacing=tuple(value/factor for value in spacing)
    size=tuple((count-1)*factor+1 for count in size)

    def distance(cell,level=top):
        if level==0:
            return levels[0].get(cell,32767*scale)
        exact=levels[level].get(cell)
        if exact is not None:
            return exact
        weights=[[(v//2,1)] if v%2==0 else [(v//2,.5),(v//2+1,.5)] for v in cell]
        return sum(wx*wy*wz*distance((x,y,z),level-1)
                   for (x,wx),(y,wy),(z,wz) in product(*weights))

    def cell_at(point):
        return tuple(round((p*.001-o)/d) for p,o,d in zip(point,origin,spacing))
    return size,spacing,top,distance,cell_at


def field_probe(field,scope,registered_source=None):
    size,spacing,top,distance,cell_at=decode_field(field)
    anchors,walls=FIELD_LANDMARKS[scope]
    excluded=[]
    if registered_source is not None and scope==1:
        _,_,lo,hi=mesh_sections(registered_source)
        selected=lambda values:tuple(x for x in values if lo[0]+.002<x[1][0]*.001<hi[0]-.002)
        excluded=[{"landmark":tag,"pointMm":pos,"reason":"outside registered lateral crop"}
                  for tag,pos in (*anchors,*walls) if not lo[0]+.002<pos[0]*.001<hi[0]-.002]
        anchors,walls=selected(anchors),selected(walls)
    steps=tuple(tuple(sign*v for v in direction)
                for direction in product((0,1),repeat=3) if any(direction) for sign in (-1,1))
    designated=[(tag,point,cell_at(point)) for tag,point in anchors]
    seed=designated[0][2]
    queue=deque([seed]) if distance(seed)>0 else deque()
    visited=set(queue)
    open_boundary=False
    while queue:
        cell=queue.popleft()
        if any(v in (0,n-1) for v,n in zip(cell,size)):
            open_boundary=True
            break
        for step in steps:
            neighbor=tuple(a+b for a,b in zip(cell,step))
            if all(0<=v<n for v,n in zip(neighbor,size)) and neighbor not in visited and distance(neighbor)>0:
                visited.add(neighbor)
                queue.append(neighbor)
    reads=[{"landmark":tag,"pointMm":p,"cell":cell,"signedDistanceM":distance(cell),"connected":cell in visited}
           for tag,p,cell in designated]
    witnesses=[{"landmark":tag,"pointMm":point,"signedDistanceM":distance(cell_at(point))}
               for tag,point in walls]
    return {"cavityIri":CAVITIES[scope],"spacingM":spacing,"latticeSize":size,"refinementLevel":top,
            "neighbors":14,"openBoundary":open_boundary,"positiveNodesDiscovered":len(visited),
            "anchors":reads,"tissueWitnesses":witnesses,"outOfCropScope":excluded,"pass":not open_boundary and
            all(x["connected"] for x in reads) and all(x["signedDistanceM"]<0 for x in witnesses)}


def write_handoff(meta,leaf,field,hmc,match,strict,preview,verify_log,cuts,receipt,cavity_gate):
    folder=package_dir()
    files=[Path(__file__),HERE/"profiles.py",HERE/"depth.py",HERE/"runtime_witness.py",HERE/"semantics.py",HERE/"crossings.py",HERE/"physical_proof.py",HERE/"field_wall_gate.py",HERE/"tissue_mask.py",
           leaf,field,hmc,strict,verify_log,receipt,folder/"element.n3",folder/"source-register.json",
           folder/"semantic-parity.json",folder/"depth-and-clearance.json",folder/"validate.log",
           folder/"canonical-reopen.log",folder/"repack.vibe",folder/"native-model-validation.json",
           folder/"parameter-ledger.json"]
    files.extend(folder/name for name,_,_ in OVERLAY_INPUTS)
    for relative in ("preview","fields-full","fields-vein","fields-air","microscope","regional-previews"):
        files.extend(p for p in (folder/relative).rglob("*") if p.is_file() and p.suffix!=".lock")
    files.extend(p for p in (folder/"export").rglob("*") if p.is_file())
    write_json(HERE/"producer-handoff.json",{
        "copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
        "job":JOB,"assetId":ASSET_IRI,"producer":PRODUCER,"candidateRun":RUN,
        "memberKey":f"outputs/{SLUG}.10d","reopenMatch":match,"identity":meta,
        "sections":cuts,"cavityIriGate":cavity_gate,
        "openScope":"Software witness of sealed reference geometry in the Synth development environment. Live QualiaPortal event integration, clinical navigation, dynamic tissue and private Sanctuary data are outside the public package.",
        "artifacts":[pin(path.resolve()) for path in dict.fromkeys(files)]
    })


def geometry_record(path,expected_negative,screen=False):
    data=topology_probe(path)
    clean=not data["degenerateTriangles"] and all(
        not any(part[k] for k in ("openEdges","nonmanifoldEdges","windingDefects")) for part in data["components"])
    data.update({"source":pin(path),"expectedInteriorComponents":expected_negative,
        "pass":clean and data["negativeComponents"]==expected_negative})
    if screen:
        vertices,faces,lo,hi=mesh_sections(path)
        points=[tuple(a+(b-a)*q/65535 for q,a,b in zip(point,lo,hi)) for point in vertices]
        crossing=surface_pair_screen(points,faces)
        data["properCrossingScreen"]=crossing
        data["pass"] &= crossing["crossingPairs"]==0
    return data


def validate_sections(folder,leaf,sources):
    records=[]
    for name,plane,index,label in PLANES:
        source=sources[index]
        regional=cut_contours(mesh_surface(source),plane)
        complete=cut_contours(mesh_surface(leaf),plane)
        records.append({"name":name,"plane":plane,"target":CAVITIES[index],"regionalContour":regional,
            "fullControlContour":complete,"pass":regional["openVertices"]==0 and len(regional["cavities"])==1})
    from physical_proof import coronal_overlap,registered_face_order,surface_check,valve_profile
    registration=[same_source_frame(sources[0],leaf)]
    _,_,a_lo,a_hi=mesh_sections(sources[1])
    _,_,prev_lo,prev_hi=mesh_sections(AIRWAY_NATIVE)
    cropped=a_lo[0]>prev_lo[0]+.001 or a_hi[0]<prev_hi[0]-.001
    if cropped:
        registration.append(coronal_overlap(sys.modules[__name__],sources[1],leaf,PLANES[1][1]))
    else:
        registration.append(surface_check(sys.modules[__name__],sources[1],leaf))
    raw=folder/"export/references/direct-organ-registration.10d"
    order=registered_face_order(sys.modules[__name__],sources[0],AIRWAY_NATIVE,raw)
    valve=valve_profile(sys.modules[__name__],sources[0])
    full_source=folder/"export/controls/full-source.10d"
    shared=section_bytes(full_source,1)==section_bytes(leaf,1)
    controls=[]
    for name,plane in EXACT_CONTROLS:
        path=folder/"export/controls"/f"{name}.json"
        doc=json.loads(path.read_text(encoding="utf-8"))
        gate=doc["source_sha256"]==sha(full_source) and all(abs(a-b)<1e-8 for a,b in zip(doc["plane_abcd"],plane))
        if name=="coronal-bronchial-bifurcation":
            from tissue_mask import visitor_group_allowed
            archival=folder/"export/authoring/diagnostics/coronal-bronchial-bifurcation-native-unfiltered.json"
            raw=json.loads(archival.read_bytes())
            display=[g for g in raw["pick_groups"] if visitor_group_allowed(doc,g)]
            deny=[g for g in raw["pick_groups"] if not visitor_group_allowed(doc,g)]
            gate &= doc["archiveSha256"]==sha(archival) and doc["lumen_triangles"]==0
            gate &= all(x["surface_region"] in (0,1) for x in display) and all(x["surface_region"]==2 for x in deny)
            gate &= sum(x["index_count"] for x in display)//3==doc["visibleTriangleCount"]
            controls.append({"name":name,"plane":plane,"descriptor":pin(path),"source":pin(full_source),
                "archivedNativeDescriptor":pin(archival),"maskedRegion2Triangles":raw["lumen_triangles"],
                "effectiveDisplayGroups":display,"pass":gate})
        else:
            controls.append({"name":name,"plane":plane,"descriptor":pin(path),"source":pin(full_source),"pass":gate})
    admitted=coronal_overlap(sys.modules[__name__],sources[1],AIRWAY_NATIVE,PLANES[1][1]) if cropped else same_source_frame(sources[1],AIRWAY_NATIVE)
    return {"contours":records,"registrations":registration,"admittedAirwayProof":admitted,"rawAssemblyOrientedFaces":order,"venousValveMorphometry":valve,"fullControls":controls,
            "airwayCropOuterBoundsM":(a_lo,a_hi),"comparisonScope":"Both directions on the common physical coronal contour within 15 mm on either side of the carina. Terminal closures bound the local field beyond those landmarks.",
            "fullGeometrySourceShared":shared,"pass":shared and admitted["pass"] and order["pass"] and
            all(r["pass"] for r in (*records,*registration,*controls))}


def main():
    folder=package_dir()
    prepare_overlay(confirm_identity())
    meta,leaf,field,hmc=produce_overlay()
    guard=cavity_iri_gate(leaf,RUN)
    match,strict=reopen_overlay()
    preview=preview_overlay()
    sources=[folder/"export"/f"{fragment[1:]}.10d" for fragment in NAMED_CAVITY_FRAGMENTS]
    micro=folder/"export/microscopy/bronchial-ciliated-epithelium.10d"
    for name,source in zip(("venous","bronchial","cellular","valve-lumen-cast"),(*sources,micro,folder/"export/views/valve-lumen-reverse-form.10d")):
        target=folder/"regional-previews"/name
        if not target.exists():
            native(folder,["preview","--asset",source,"--out",target],target.with_name(f"{name}-preview.log"),gpu=True)
    verify_log=verify_overlay()
    validate=validate_overlay(leaf)
    registrations=validate_sections(folder,leaf,sources)
    geometry=geometry_record(leaf,2,screen=True)
    fields=[field_probe(folder/"export"/f"{fragment[1:]}.sdfb",i,sources[i]) for i,fragment in enumerate(NAMED_CAVITY_FRAGMENTS)]
    from field_wall_gate import signed_topology
    independent=signed_topology(sys.modules[__name__],folder/"export"/f"{NAMED_CAVITY_FRAGMENTS[1][1:]}.sdfb",sources[1],1)
    whole=[field_probe(field,i) for i in range(2)]
    rig=rig_children(leaf)
    from runtime_witness import witness
    runtime=witness(sys.modules[__name__],folder/"export/references/admitted-wave61-airway.10d",micro,leaf)
    receipt=folder/"verification.json"
    write_json(receipt,{"copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
        "identity":meta,"cavityIriGate":guard,"registeredSectionEvidence":registrations,
        "topology":geometry,"nativeSignedRegionalFields":fields,"independentTriangleBarrierGate":independent,"wholeFieldProbes":whole,"rigJoints":rig,
        "depthAndClearanceReplay":runtime,"nativeModelValidate":pin(validate),"nativeOutputVerify":pin(verify_log),
        "strictReopen":match},overwrite=True)
    assert match and guard["pass"] and registrations["pass"] and geometry["pass"]
    assert all(s["pass"] for s in fields) and independent["pass"],(fields,independent)
    assert all(meta[k] for k in ("has_holo","has_sdfb","has_cbld","has_skl2")) and not meta["has_aref"]
    if RUN=="canonical":
        write_handoff(meta,leaf,field,hmc,match,strict,preview,verify_log,guard["sections"],receipt,guard)


def point_surface_distance(point,surface):
    """Minimum Euclidean distance to oriented native triangles."""
    def sub(a,b):
        return tuple(x-y for x,y in zip(a,b))
    def dot(a,b):
        return sum(x*y for x,y in zip(a,b))
    def segment_distance(a,b):
        ab=sub(b,a)
        fraction=max(0,min(1,dot(sub(point,a),ab)/dot(ab,ab)))
        return sum((p-(x+fraction*d))**2 for p,x,d in zip(point,a,ab))
    closest=float("inf")
    for a,b,c in surface:
        ab,ac,ap=sub(b,a),sub(c,a),sub(point,a)
        d00,d01,d11=dot(ab,ab),dot(ab,ac),dot(ac,ac)
        d20,d21=dot(ap,ab),dot(ap,ac)
        den=d00*d11-d01*d01
        if den>1e-30:
            v=(d11*d20-d01*d21)/den
            w=(d00*d21-d01*d20)/den
            if v>=0 and w>=0 and v+w<=1:
                d=sum((p-(x+v*y+w*z))**2 for p,x,y,z in zip(point,a,ab,ac))
                closest=min(closest,d)
                continue
        closest=min(closest,segment_distance(a,b),segment_distance(b,c),segment_distance(c,a))
    return sqrt(closest)


def same_source_frame(source,combined,tolerance=.000012):
    """Prove oriented native face inclusion despite envelope-specific quantization."""
    def native_points(path):
        raw,faces,lo,hi=mesh_sections(path)
        return [tuple(a+(b-a)*q/65535 for q,a,b in zip(p,lo,hi)) for p in raw],faces
    joint,joint_faces=native_points(combined)
    part,part_faces=native_points(source)
    slots=defaultdict(list)
    def cell(p):
        return tuple(round(x/tolerance) for x in p)
    for i,p in enumerate(joint):
        slots[cell(p)].append(i)
    matches=[]
    distances=[]
    for p in part:
        slots_near=(tuple(a+b for a,b in zip(cell(p),d)) for d in product((-1,0,1),repeat=3))
        candidates=[j for v in slots_near for j in slots[v]]
        if not candidates:
            matches.append(-1)
            distances.append(float("inf"))
            continue
        distance,j=min((sum((a-b)**2 for a,b in zip(p,joint[j])),j) for j in candidates)
        distances.append(sqrt(distance))
        matches.append(j)
    oriented=set()
    for a,b,c in joint_faces:
        oriented.update(((a,b,c),(b,c,a),(c,a,b)))
    matched_faces=sum(tuple(matches[i] for i in f) in oriented for f in part_faces)
    return {"part":pin(source),"combined":pin(combined),"matchedFaces":matched_faces,"sourceFaces":len(part_faces),
            "maxVertexResidualM":max(distances),"quantizationToleranceM":tolerance,
            "pass":matched_faces==len(part_faces) and max(distances)<=tolerance}


def q_hash(iri):
    value=0xcbf29ce484222325
    for byte in iri.encode("utf-8"):
        value=((value ^ byte)*0x100000001b3) & 0xffffffffffffffff
    return value & 0x0fffffffffffffff


def rig_children(leaf):
    rig=section_bytes(leaf,0x10)
    assert rig[:4]==b"SKL2"
    version,_,count=unpack_from("<HHH",rig,4)
    intended=rig_records()
    assert version==2 and count==len(intended) and len(rig)>=32+64*count
    records=[]
    for i,(key,parent,length,swing,twist) in enumerate(intended):
        iri=key if key.startswith("urn:") else ASSET_IRI+"#"+key
        offset=32+64*i
        joint_id,parent_index=unpack_from("<QH",rig,offset)
        angles=unpack_from("<4f",rig,offset+16)
        length_native=unpack_from("<f",rig,offset+40)[0]
        valid=(joint_id==q_hash(iri) and parent_index==(parent if parent is not None else 65535)
               and all(abs(x-y)<1e-6 for x,y in zip(angles,(swing,swing,twist,twist)))
               and abs(length_native-length)<1e-6)
        records.append({"iri":iri,"hash64":f"{joint_id:016x}","parentIndex":parent_index,
                        "swingTwistRadians":angles,"lengthM":length_native,"pass":valid})
    assert all(j["pass"] for j in records),records
    return records


def section_bytes(path, want):
    data = path.read_bytes()
    table,count = unpack_from("<II",data,56)
    for i in range(count):
        row = table+24*i
        if data[row]==want:
            pos,size=unpack_from("<II",data,row+4)
            return data[pos:pos+size]
    raise ValueError(f"Missing 10D section {want}")


if __name__ == "__main__" and "--probe" not in sys.argv:
    main()

