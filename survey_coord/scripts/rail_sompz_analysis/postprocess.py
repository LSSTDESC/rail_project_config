"""Convert raw rail_sompz pipeline outputs into a submission-style format.
"""
import argparse

import numpy as np
import qp
import tables_io

N_TOMO_BINS = 5


def postprocess(scenario: str, suffix: str, run_dir: str, variant_dir: str, submit_dir: str) -> None:
    object_id = tables_io.read(f"{run_dir}/wide_combined.hdf5")["object_id"]

    bhat = tables_io.read(f"{variant_dir}/bhat_for_wide_data.hdf5")["bhat_for_wide_data"]
    tomo_bin_index = np.asarray(bhat, dtype=np.int64)
    assert len(tomo_bin_index) == len(object_id), (
        f"bhat length {len(tomo_bin_index)} != wfd object count {len(object_id)}"
    )

    bhat_out = f"{submit_dir}/survey_coord_sc_{scenario}{suffix}_bhat_wfd.hdf5"
    tables_io.write(
        {"object_id": object_id, "tomo_bin_index": tomo_bin_index}, bhat_out
    )
    print(f"wrote {bhat_out}")

    n_objects = np.array(
        [np.sum(tomo_bin_index == i) for i in range(N_TOMO_BINS)]
    )

    nz_ens = qp.read(f"{variant_dir}/nz.hdf5")
    assert nz_ens.npdf == N_TOMO_BINS, f"expected {N_TOMO_BINS} tomo bins, got {nz_ens.npdf}"
    nz_ens.set_ancil({"n_objects": n_objects})

    nz_out = f"{submit_dir}/survey_coord_sc_{scenario}{suffix}_nz_estimate_wfd.hdf5"
    nz_ens.write_to(nz_out)
    print(f"wrote {nz_out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario", choices=["1yr", "4yr", "10yr"])
    parser.add_argument("--suffix", default="")
    parser.add_argument("--run-dir", default=None)
    parser.add_argument("--variant-dir", default=None)
    parser.add_argument("--submit-dir", default=".")
    args = parser.parse_args()
    run_dir = args.run_dir or f"run/sc_{args.scenario}"
    variant_dir = args.variant_dir or f"{run_dir}/spec{args.suffix}_combined_v2"
    postprocess(args.scenario, args.suffix, run_dir, variant_dir, args.submit_dir)
