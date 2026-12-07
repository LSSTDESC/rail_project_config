#!/bin/bash
## perlmutter
#SBATCH --qos=regular
#SBATCH --time=48:00:00
#SBATCH --nodes=1
#SBATCH -C cpu  # perlmutter only
#SBATCH --account=des
#SBATCH --error="run_%x.err"
#SBATCH --output="run_%x.out"
#SBATCH --mail-type=ALL
#SBATCH --mail-user=jmyles@astro.princeton.edu

cd "${SLURM_SUBMIT_DIR:-$(dirname "$0")}"

command -v module &>/dev/null || source /usr/share/lmod/lmod/init/bash
module load conda
eval "$(conda shell.bash hook)"
conda activate nzdc_rail_sompz

set -euo pipefail
scenario="$1"

echo "##### [sc_${scenario}] starting $(date) #####"
./run_a_lsst_desi_combination.sh "$scenario" ''
echo "##### [sc_${scenario}] done $(date) #####"

suffixes=('_50_min' '_70_min' '_141_min' '_200_min')
pids=()
for spec_suffix in "${suffixes[@]}"; do
    echo "##### [sc_${scenario}${spec_suffix}] starting $(date) (backgrounded) #####"
    ./run_a_lsst_desi_combination.sh "$scenario" "$spec_suffix" \
        > "run_sc_${scenario}${spec_suffix}.log" 2>&1 &
    pids+=("$!")
done

fail=0
for i in "${!pids[@]}"; do
    if wait "${pids[$i]}"; then
        echo "##### [sc_${scenario}${suffixes[$i]}] done $(date) #####"
    else
        echo "##### [sc_${scenario}${suffixes[$i]}] FAILED $(date) -- see run_sc_${scenario}${suffixes[$i]}.log #####" >&2
        fail=1
    fi
done
exit "$fail"