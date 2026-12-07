#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"

for scenario in 1yr 4yr 10yr; do
    echo "submitting sc_${scenario}..."
    sbatch --job-name="sc_${scenario}" run_year.sh "$scenario"
done
