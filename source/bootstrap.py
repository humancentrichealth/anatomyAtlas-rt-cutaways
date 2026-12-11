from pathlib import Path
p=Path("author.py")
s=p.read_text(encoding="utf-8")
s=s.replace("from profiles import dimensions, STAGES\nfrom airway_junction import branches","from profiles import airway_calls,venous_rings,VEIN_X,VEIN_Z,AIRWAY_NATIVE,PRECEDENT")
s=s.replace("Wave 67 late fetal maturation, based on the Wave 62 fetal viscera production path.","Wave 68 registered venous and bronchial runtime cutaway and depth measurement.")
s=s.replace('JOB = "FETAL-LATE"','JOB = "RT-CUTAWAYS"')
s=s.replace('w67-p3-fetal-late-ga28-ga40','w68-p3-rt-cutaways-multiscale')
s=s.replace('development:fetal:human-fetal-ga28-to-ga40-near-term-craniosomatic-visceral-and-brainstem-alveolar-maturation-skl2','runtime:adult-reference:registered-multiscale-organ-to-cellular-cutaway-and-radial-tissue-depth-picking-envelope-skl2')
s=s.replace('FETAL_CANDIDATE','CUTAWAY_CANDIDATE').replace('#registered-late-fetal-tissue','#registered-venous-and-bronchial-tissue')
a=s.index("NAMED_CAVITY_FRAGMENTS")
b=s.index("OVERLAY_INPUTS",a)
s=s[:a]+'''NAMED_CAVITY_FRAGMENTS = (
    "#enclosed-venous-valvular-conduit-lumen",
    "#segmental-bronchial-mucosal-airway-lumen",
)
CAVITIES=[ASSET_IRI+part for part in NAMED_CAVITY_FRAGMENTS]
PLANES=(
    ("sagittal-venous-valve-enclosure",(1,0,0,-VEIN_X),0,"Longitudinal sagittal section through the paired venous sinuses and leaflets"),
    ("coronal-bronchial-bifurcation",(0,0,1,-.0018),1,"Admitted posterior-offset coronal section through the bronchial bifurcation"),
    ("oblique-multiscale-tissue-depth",(.8,.6,0,-(.8*VEIN_X+.6*.0018)),0,"Oblique registered tissue section across both valve attachments"),
)
EXACT_CONTROLS=(
    ("sagittal-venous-valve-enclosure",PLANES[0][1]),
    ("coronal-bronchial-bifurcation-exact",(0,0,1,.007)),
    ("oblique-multiscale-tissue-depth",PLANES[2][1]),
)
REFERENCES=(
    ("bronchus",7399,"Bronchus","0002185","bronchus"),
    ("great-saphenous-vein",21385,"Great saphenous vein","0001118","great saphenous vein"),
)
SOURCES=(
    ("https://pubmed.ncbi.nlm.nih.gov/14695589/",2003,"Human cadaveric microvenous valve morphology in the superficial lower limb."),
    ("https://pubmed.ncbi.nlm.nih.gov/21937518/",2011,"Adult great saphenous venous ostial leaflet morphology and anatomical variation."),
    ("https://pmc.ncbi.nlm.nih.gov/articles/PMC5628810/",2017,"Optical coherence tomography of human airway wall layers calibrated against histology."),
    ("https://pmc.ncbi.nlm.nih.gov/articles/PMC9463401/",2022,"Validated human airway wall optical sections provide regional microanatomy context."),
)
'''+s[b:]
a=s.index("def branched_vibe")
b=s.index("def seal_invoke",a)
s=s[:a]+'''def sculpt_vibe():
    rows=[HEADER.replace("# ","// "), 'requires [capability("capability.invoke")];']
    rows.extend(airway_calls())
    rows.extend((
        loft_invoke("venous_abluminal",vibe_sections(venous_rings()),"linear"),
        loft_invoke("venous_luminal",vibe_sections(venous_rings(True)),"linear"),
        assemble_vibe("vein_parts",("venous_abluminal","venous_luminal")),
        weld("vein_wall","vein_parts"),
        assemble_vibe("regions",("vein_wall","bronchial_wall")),
        weld("wall_mesh","regions"),
    ))
    return "\\n".join(rows)+"\\n"


'''+s[b:]
a=s.index("GEOMETRY_LEAVES")
b=s.index("def run_native_source",a)
s=s[:a]+'''GEOMETRY_LEAVES=(("anatomy","wall_mesh"),("vein","vein_wall"),("airway","bronchial_wall"))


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
    rows=[sculpt_vibe()]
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


'''+s[b:]
a=s.index("def probe()")
b=s.index("def sha(",a)
s=s[:a]+'''def probe():
    folder=package_dir()/"geometry"
    export=run_native_source(folder,overlay_vibe()[0])
    for key,_ in GEOMETRY_LEAVES:
        leaf=export/f"{key}.10d"
        if not (folder/f"{key}-preview").exists():
            native(folder,["preview","--asset",leaf,"--out",folder/f"{key}-preview"],
                 folder/f"{key}-preview.log",gpu=True)


'''+s[b:]
p.write_text(s,encoding="utf-8")
