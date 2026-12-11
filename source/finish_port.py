# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
from pathlib import Path
p=Path("author.py")
s=p.read_text()
a=s.index('def overlay_n3')
b=s.index('def overlay_shacl',a)
s=s[:a]+'''def overlay_n3():
    import semantics
    return semantics.n3(sys.modules[__name__])


'''+s[b:]
s=s.replace('a:LateFetalMaturationShape a sh:NodeShape ; sh:targetClass a:LateFetalMaturation ;\n    sh:property a:ThreeCavityProperty, a:ThreeStageProperty .\na:ThreeCavityProperty a sh:PropertyShape ; sh:path a:lumenCavity ; sh:minCount 3 ; sh:maxCount 3 ; sh:nodeKind sh:IRI .\na:ThreeStageProperty a sh:PropertyShape ; sh:path a:hasStage ; sh:minCount 3 ; sh:maxCount 3 ; sh:nodeKind sh:IRI .','''a:RegisteredMultiscaleCutawayShape a sh:NodeShape ; sh:targetClass a:RegisteredMultiscaleCutaway ;
    sh:property a:TwoCavityProperty .
a:TwoCavityProperty a sh:PropertyShape ; sh:path a:lumenCavity ; sh:minCount 2 ; sh:maxCount 2 ; sh:nodeKind sh:IRI .
a:RadialTileShape a sh:NodeShape ; sh:targetClass a:PhysicallyRegisteredMicroscopicReference ;
    sh:property a:DepthLayerProperty .
a:DepthLayerProperty a sh:PropertyShape ; sh:path a:radialLayer ; sh:minCount 4 ; sh:maxCount 4 ; sh:nodeKind sh:IRI .''')
s=s.replace('<FetalAnchor> {{\n    a:gestationalMinWeek xsd:integer ;\n    a:gestationalMaxWeek xsd:integer ;\n    a:hasStage IRI {{3}} ;\n    a:lumenCavity IRI {{3}}\n}}','<RegisteredCutaway> {{ a:lumenCavity IRI {{2}} }}\n<RadialTile> {{ a:radialLayer IRI {{4}} }}')
s=s.replace('type: LateFetalMaturation','type: RegisteredMultiscaleCutaway').replace('  axes: [fetal left, cranial, anterior]','  axes: [anatomical left, superior, anterior]')
s=s.replace('ageBasis: obstetric gestational weeks\ngestationalReferenceWeeks: [28, 34, 40]\ncanonicalGeometryWeek: 40\nphysics:\n  developmentalInterpolation: discrete teaching stages','''referenceScope: Public synthetic adult dissection comparison
physics:
  registeredMetres: true
  microscopeLocalMetresToPhysicalMetres: 0.001
  cameraClearance: outputs/runtime/depth-and-clearance.json''')
s=s.replace('L0: Signed distance to the visceral and lumen interfaces','L0: Signed distance to the venous and bronchial wall and lumen interfaces')
s=s.replace('L1: SKL2 fetal flexion, regional registration and cavity identifiers','L1: SKL2 registered cutaway axes and clearance reference hierarchy')
s=s.replace('L2: No blood-flow or tissue-deformation simulation','L2: Static cropped lumina and tissue walls')
s=s.replace('L4: Cerebral sulcation, posterior fossa, terminal pulmonary sacs and fetal gut','L4: Registered bronchial mucosa and illustrative ciliated cells')
s=s.replace('L5: Registered craniosomatic and thoracoabdominal topography','L5: Public reference specimens in comparison layout')
a=s.index('def overlay_species')
b=s.index('def sparql_read',a)
s=s[:a]+'''def overlay_species():
    import semantics
    return semantics.species(sys.modules[__name__])


'''+s[b:]
a=s.index('        "nativeMethodPredecessors"')
b=s.index('    })',a)
s=s[:a]+'''        "anatomySources":[
            {"asset":pin(AIRWAY_NATIVE),"source":pin(PRECEDENT/"author.py"),
             "use":"Same Wave 61 station data and native loft/closed-cavity construction. Organ coordinates retained."},
            {"asset":pin(HERE.parent.parent/"anatomy-wave67/fetal-late-ga28-ga40-r2/author.py"),
             "use":"Native deterministic section packaging and registered geometry verification pattern."},
        ],
        "clinicalEvidenceScope":"Public synthetic general adult reference. No Sanctuary records or histological specimen data.",
'''+s[b:]
a=s.index('def stage_pass')
b=s.index('def mesh_sections',a)
s=s[:a]+'''def microscope_pass():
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
    report=witness(sys.modules[__name__],
        phase_folder(2)/"export"/f"{NAMED_CAVITY_FRAGMENTS[1][1:]}.10d",
        microscopic[0][3],phase_folder(0)/"export"/f"{SLUG}.10d")
    runtime_path=folder/"depth-and-clearance.json"
    write_json(runtime_path,report)
    bindings=[(filename,kind,key,folder/filename) for filename,kind,key in OVERLAY_INPUTS]
    bindings.extend(retained)
    bindings.extend((
        ("retained-runtime","json","runtime/depth-and-clearance.json",runtime_path),
        ("runtime-witness-source","text","authoring/runtime_witness.py",HERE/"runtime_witness.py"),
        ("depth-source","text","authoring/depth.py",HERE/"depth.py"),
        ("admitted-airway","10d","references/admitted-wave61-airway.10d",AIRWAY_NATIVE),
        ("microscope-source","vibe","authoring/microscope.vibe",folder/"microscope/source.vibe"),
    ))
    for i in range(3):
        source=phase_folder(i)/"source.vibe"
        bindings.append((f"section-source-{i}.vibe","vibe",f"authoring/section-source-{i}.vibe",source))
    rows=[f'{{key: "{key}", kind: "{kind}", input: "{input_key}"}}' for input_key,kind,key,_ in bindings]
    pack=folder/"repack.vibe"
    write_text(pack,HEADER.replace("# ","// ")+"let mut asset = {files: [\\n"+",\\n".join(rows)+"\\n]};\\n")
    preflight(pack.read_text(encoding="utf-8"))
    args=["produce","--profile","files","--quality-profile","production16","--source",pack,"--out",hmc,
          "--export-dir",export,"--present",folder/f"{SLUG}.html"]
    for key,kind,source in dict.fromkeys((key,kind,source) for key,kind,_,source in bindings):
        args+=["--input",key,kind,source]
    native(folder,args,folder/"repack.log")
    return identity_from_10d(leaf),leaf,field,hmc



'''+s[b:]
s=s.replace('    export = run_native_source(folder,vibe)\n    return [(f"retained/{key}"','    export = folder/"export" if (folder/"source-leaf.hmc").exists() else run_native_source(folder,vibe)\n    return [(f"retained/{key}"',1)
s=s.replace('SKL2 static late-fetal reference flexion; numerical dynamics outside scope','SKL2 section orientations and microscope registration constraints')
s=s.replace('"Donor-specific mass", "Mineral density", "Tissue load, neuromuscular actuation and subject-specific motion"','"Donor-specific mass", "Mineral density", "Tissue mechanics and live patient camera navigation"')
a=s.index('FIELD_LANDMARKS=')
b=s.index('def decode_field',a)
s=s[:a]+'''FIELD_LANDMARKS=(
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


'''+s[b:]
a=s.index('def write_handoff')
b=s.index('def geometry_record',a)
s=s[:a]+'''def write_handoff(meta,leaf,field,hmc,match,strict,preview,verify_log,cuts,receipt,cavity_gate):
    folder=package_dir()
    files=[Path(__file__),HERE/"profiles.py",HERE/"depth.py",HERE/"runtime_witness.py",HERE/"semantics.py",HERE/"crossings.py",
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


'''+s[b:]
a=s.index('def stage_receipts')
b=s.index('def point_surface_distance',a)
s=s[:a]+'''def main():
    folder=package_dir()
    prepare_overlay(confirm_identity())
    meta,leaf,field,hmc=produce_overlay()
    guard=cavity_iri_gate(leaf,RUN)
    match,strict=reopen_overlay()
    preview=preview_overlay()
    sources=[folder/"export"/f"{fragment[1:]}.10d" for fragment in NAMED_CAVITY_FRAGMENTS]
    micro=folder/"export/microscopy/bronchial-ciliated-epithelium.10d"
    for name,source in zip(("venous","bronchial","cellular"),(*sources,micro)):
        target=folder/"regional-previews"/name
        if not target.exists():
            native(folder,["preview","--asset",source,"--out",target],target.with_name(f"{name}-preview.log"),gpu=True)
    verify_log=verify_overlay()
    validate=validate_overlay(leaf)
    registrations=validate_sections(folder,leaf,sources)
    geometry=geometry_record(leaf,2,screen=True)
    fields=[field_probe(folder/"export"/f"{fragment[1:]}.sdfb",i) for i,fragment in enumerate(NAMED_CAVITY_FRAGMENTS)]
    whole=[field_probe(field,i) for i in range(2)]
    rig=rig_children(leaf)
    from runtime_witness import witness
    runtime=witness(sys.modules[__name__],sources[1],micro,leaf)
    receipt=folder/"verification.json"
    write_json(receipt,{"copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
        "identity":meta,"cavityIriGate":guard,"registeredSectionEvidence":registrations,
        "topology":geometry,"nativeSignedRegionalFields":fields,"wholeFieldProbes":whole,"rigJoints":rig,
        "depthAndClearanceReplay":runtime,"nativeModelValidate":pin(validate),"nativeOutputVerify":pin(verify_log),
        "strictReopen":match},overwrite=True)
    assert match and guard["pass"] and registrations["pass"] and geometry["pass"]
    assert all(s["pass"] for s in fields),fields
    assert all(meta[k] for k in ("has_holo","has_sdfb","has_cbld","has_skl2")) and not meta["has_aref"]
    if RUN=="canonical":
        write_handoff(meta,leaf,field,hmc,match,strict,preview,verify_log,guard["sections"],receipt,guard)


'''+s[b:]
a=s.index('def validate_sections')
b=s.index('def main',a)
s=s[:a]+'''def validate_sections(folder,leaf,sources):
    records=[]
    for name,plane,index,label in PLANES:
        source=sources[index]
        regional=cut_contours(mesh_surface(source),plane)
        complete=cut_contours(mesh_surface(leaf),plane)
        records.append({"name":name,"plane":plane,"target":CAVITIES[index],"regionalContour":regional,
            "fullControlContour":complete,"pass":regional["openVertices"]==0 and len(regional["cavities"])==1})
    registration=[same_source_frame(source,leaf) for source in sources]
    full_source=folder/"export/controls/full-source.10d"
    shared=section_bytes(full_source,1)==section_bytes(leaf,1)
    controls=[]
    for name,plane in EXACT_CONTROLS:
        path=folder/"export/controls"/f"{name}.json"
        doc=json.loads(path.read_text(encoding="utf-8"))
        controls.append({"name":name,"plane":plane,"descriptor":pin(path),"source":pin(full_source),
            "pass":doc["source_sha256"]==sha(full_source) and all(abs(a-b)<1e-8 for a,b in zip(doc["plane_abcd"],plane))})
    admitted=same_source_frame(sources[1],AIRWAY_NATIVE)
    return {"contours":records,"registrations":registration,"admittedAirwayProof":admitted,"fullControls":controls,
            "fullGeometrySourceShared":shared,"pass":shared and admitted["pass"] and
            all(r["pass"] for r in (*records,*registration,*controls))}


'''+s[b:]
p.write_text(s,encoding="utf-8")

