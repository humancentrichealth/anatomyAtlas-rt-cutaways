# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
from pathlib import Path
import re
import author as a
import sys
folder_name=sys.argv[3] if len(sys.argv)>3 else "airway-carina-paired"
accepted=Path(folder_name,"fields-air/source.vibe").read_text(encoding="utf-8")
bounds=sys.argv[1]
working=accepted.replace("narrow_band_voxels: 4.0","narrow_band_voxels: 4.0, refinement_bounds: "+bounds)
folder=a.HERE/sys.argv[2]/"fields-air"
print(a.run_native_source(folder,working),flush=True)
