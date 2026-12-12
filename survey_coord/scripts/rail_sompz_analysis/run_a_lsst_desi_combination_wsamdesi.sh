#!/usr/bin/env bash
# Run the full rail_sompz pipeline for one survey_coord scenario and one
# spec-sample variant.
# Usage: ./run_a_lsst_desi_combination.sh 1yr ''        # default spec_combined_v3 sample
#        ./run_a_lsst_desi_combination.sh 1yr '_50_min' # spec_50_min_combined_v3 sample
set -euo pipefail
cd "$(dirname "$0")"

export PATH="$(python -c 'import sys; print(sys.exec_prefix)')/bin:${PATH}"

scenario="$1"
spec_suffix="${2:-}"
combo="sc_${scenario}"
spec_variant="spec${spec_suffix}_combined_v3"
variant_dir="run/${combo}/${spec_variant}"

bhat_out="survey_coord_${combo}${spec_suffix}_bhat_wfd.hdf5"
nz_out="survey_coord_${combo}${spec_suffix}_nz_estimate_wfd.hdf5"
if [[ -f "$bhat_out" && -f "$nz_out" ]]; then
    echo "=== [${combo}${spec_suffix}] ${bhat_out} and ${nz_out} already exist, skipping ==="
    exit 0
fi

mkdir -p "run/${combo}"

echo "=== [${combo}] concatenating DDF files ==="
python prep_deep_data_sam.py "$scenario" "run/${combo}/deep_combined_v3.hdf5"

echo "=== [${combo}] cleaning wide (WFD) data ==="
python prep_wide_data.py "$scenario" "run/${combo}/wide_combined.hdf5"

echo "=== [${combo}] run Sam DESI deep selection ==="
python make_desideep_sam.py "$scenario" "run/${combo}/placehold"

if [[ -f "run/${combo}/model_deep.pkl" && -f "run/${combo}/model_wide.pkl" ]]; then
    echo "=== [${combo}] model_deep.pkl and model_wide.pkl already exist, skipping inform ==="
else
    echo "=== [${combo}] inform (training deep+wide SOMs) ==="
    ceci "configs/v1/${combo}_inform.yml"
fi

if [[ -f "run/${combo}/assignment_deepdeep.hdf5" && -f "run/${combo}/assignment_deepwide.hdf5" \
   && -f "run/${combo}/assignment_widewide.hdf5" && -f "run/${combo}/pc_chat.hdf5" ]]; then
    echo "=== [${combo}] shared balrog assignments + pc_chat already exist, skipping shared estimate ==="
else
    echo "=== [${combo}] estimate (shared: deepdeep/deepwide/widewide assignment, pc_chat) ==="
    ceci "configs/${combo}_estimate_v3_shared.yml"
fi

mkdir -p "$variant_dir"

echo "=== [${combo}${spec_suffix}] estimate (spec-dependent: assignment_deepspec/widespec, p(z|c), tomo bins, n(z)) ==="
ceci "configs/${combo}_estimate_v3${spec_suffix}.yml"

# echo "=== [${combo}${spec_suffix}] postprocess into submission format ==="
# python postprocess.py "$scenario" --run-dir "run/${combo}" --variant-dir "$variant_dir" --suffix "$spec_suffix" --submit-dir "."

echo "=== [${combo}${spec_suffix}] done ==="
