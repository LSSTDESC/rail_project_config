"""Shared non-detection handling for rail_sompz submission data prep.

Simulated flux <= 0 can't be converted to a magnitude, so the public data
ships those objects with a non-finite mag/mag_err: NaN for flux < 0
(log of a negative number), or +inf for flux == 0 exactly (log(0) = -inf,
times -2.5 = +inf) -- seen in both forms across different public files.
SOMPZInformer's convert_to_flux + set_threshold machinery floors near-zero
*flux* to thresh_val after converting mag -> flux, but a non-finite mag
survives that floor untouched (e.g. NaN < x and inf < x are always False)
and poisons SOM training -- see rail_sompz's som.py "nan in w" warning,
or (for the +inf case) a SOM that silently collapses every object onto a
single cell with no warning at all.

ZERO_POINT/THRESH_VAL/THRESH_VAL_ERR below match every configs/*_config.yml
in this submission. NONDETECTION_MAG/_ERR are the mag/mag_err values that
mag2flux/magerr2fluxerr map exactly onto that existing flux floor, so
fixed non-detections are handled identically to any other sub-threshold
measurement already handled downstream.
"""
import numpy as np

ZERO_POINT = 30.0
THRESH_VAL = 1.0e-5
THRESH_VAL_ERR = 1.0e-5

NONDETECTION_MAG = ZERO_POINT - 2.5 * np.log10(THRESH_VAL)
NONDETECTION_MAG_ERR = 2.5 * THRESH_VAL_ERR / (THRESH_VAL * np.log(10))


def fix_nondetections(table: dict) -> dict:
    """Replace non-finite (NaN or +/-inf) mag/mag_err pairs with the
    non-detection placeholder.

    Returns a new dict; `table` is not modified.
    """
    out = dict(table)
    for col in list(out):
        if not col.startswith("mag_") or col.endswith("_err"):
            continue
        err_col = f"{col}_err"
        if err_col not in out:
            continue
        mag = np.array(out[col], dtype=float)
        err = np.array(out[err_col], dtype=float)
        mask = ~np.isfinite(mag) | ~np.isfinite(err)
        if mask.any():
            mag[mask] = NONDETECTION_MAG
            err[mask] = NONDETECTION_MAG_ERR
            out[col] = mag
            out[err_col] = err
    return out


def make_goldcut(table: dict, magcol: str, maglim: float) -> dict:
    """return just the i<25.3 portion of a dict
    """
    if magcol not in list(table):
        raise ValueError(f"column {magcol} not in dict")
    out = {}
    mask = table[magcol] < maglim
    for col in list(table):
        out[col] = table[col][mask]

    return out
