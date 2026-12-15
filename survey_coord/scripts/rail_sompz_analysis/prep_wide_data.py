"""Clean the survey_coord wide-field (wfd) file per scenario.

The public wfd file ships as a single file already, so there's no shard
concatenation to do here (unlike prep_deep_data.py) -- but it has the same
NaN mag/mag_err for simulated flux <= 0 that crashes SOM training, so those
are imputed before every wide pipeline stage reads it (see preprocess.py).
"""
import argparse
import os

import numpy as np
import tables_io

from preprocess import fix_nondetections, make_goldcut

PUBLIC_DIR = "/global/cfs/projectdirs/lsst/groups/PZ/data/survey_coord"
APPLY_GOLDCUT = True

def clean(scenario: str, out_path: str) -> None:
    if os.path.exists(out_path):
        print(f"{out_path} already exists, skipping")
        return

    data = tables_io.read(f"{PUBLIC_DIR}/survey_coord_sc_{scenario}_wfd.hdf5")
    cleaned = fix_nondetections(data)
    if APPLY_GOLDCUT:
        cleaned = make_goldcut(cleaned, 'mag_i_lsst', 25.3)
    # SOMPZnz_fast's use_bin_conditioning path requires an overlap_weight
    # column (a DES-style deep/wide overlap-region weight); this data has no
    # such concept, so every object gets full weight (1.0), matching this
    # codebase's own no-overlap-weighting default elsewhere.
    cleaned["overlap_weight"] = np.ones(len(cleaned["object_id"]))
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    tables_io.write(cleaned, out_path)
    print(f"wrote {out_path} ({len(cleaned['object_id'])} objects)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario", choices=["1yr", "4yr", "10yr"])
    parser.add_argument("out_path")
    args = parser.parse_args()
    clean(args.scenario, args.out_path)
