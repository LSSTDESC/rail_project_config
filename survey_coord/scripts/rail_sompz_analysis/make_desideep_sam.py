# Dec 11, 2026
# make mock desi-deep strategy
import numpy as np
import pandas as pd
import tables_io
import matplotlib.pyplot as plt
from scipy.interpolate import interp1d
import argparse
import os

def make_flat_distn(infile):
    # infile = "deep_combined_v2.hdf5"
    df = tables_io.read(infile, tType=3)
    gold = df[df['mag_i_lsst']<25.3]
    mbins = np.linspace(20,25.3,54)
    tnbin, tbins = np.histogram(gold['mag_i_lsst'], bins=mbins)
    goldfrac = np.amax(tnbin)/tnbin
    goldfrac /= np.amax(goldfrac)
    bc = 0.5*(tbins[1:] + tbins[:-1])
    fracfunc = interp1d(bc, goldfrac, bounds_error=False, fill_value=0.0)
    flatflag = []
    for mag in gold['mag_i_lsst']: 
        xfrac = fracfunc(mag)
        draw = np.random.uniform()
        if draw < xfrac:
            flatflag.append(True)
        else:
            flatflag.append(False)

    gold['flatflag'] = np.array(flatflag, dtype=bool)
    flatfile = infile.replace("deep_combined_v3.hdf5", "DESIDEEP_flat_file.hdf5")

    flat = gold[gold['flatflag']]
    tables_io.write(flat, flatfile)

    #tables_io.write(flat, "./ITERATIVE/deep_comb_flat.hdf5")
    return flat

# used by Biprateep's model
def sigma(m):
    return 1./(1. + np.exp(-1.*m))

def main(scenario: str, out_path: str) -> None:
    """
    makes a desi-deep mock sample a few steps:
    1) make a flattened mag distribution to draw from
    2) create a grid of models from Dey et al for different
       DESI exposure time succes rates per obs time
    3) iterate through chunks of data.
    3a)For first chunk, check success against 5 hour DESI
       model, put those that pass in a 'keep' dataframe.
    3b)Hold over the failures into the next chunk, filling
       the remaining spots with new galaxies up to the
       chunksize, increment the exposure time by 5hrs.
    3c)Separate new chunk, which includes prev failures
       and new galaxies by total eposure time, keep
       successes, hold over failures, and loop until
       total exposure time reached

    **note** generate a single np.random.uniform at the
    beginning for each galaxy, do not draw each time,
    that should maintain the proper fractions, and you
    can think of this as simulating galaxies that are
    difficult to get a specz for in the sample
    """

    #output_yr_chunks and output_years are tied together!
    output_yr_chunks = np.array([0, 1, 3, 7, 15], dtype=int)
    output_years = ["5yr", "10yr", "20yr", "40yr", "80yr"]
    # set up outfile names
    spec_outfiles = list([out_path.replace('placehold', f'DESIDEEP_Sam_{suffix}.hdf5') for suffix in output_years])
    print(spec_outfiles)
    big_outfiles = list([out_path.replace('placehold', f'ALLSPEC_with_DESIDEEP_Sam_{suffix}.hdf5') for suffix in output_years])
    print(big_outfiles)
    
    other_specfile = out_path.replace("placehold", "spec_nodesi_combined_v3.hdf5")
    print(f"other specfile: {other_specfile}")
    odf = tables_io.read(other_specfile, tType=3)
    
    chunksize = 20_000
    #infile = "deep_combined_v2.hdf5"
    #infile = "run/${combo}/deep_combined_v3.hdf5"
    infile = out_path.replace('placehold', "deep_combined_v3.hdf5")
    print(f"read combined deep data from {infile}")
    print("making flat distribution")
    df = make_flat_distn(infile)

    # shuffle the ordering of the file as the deep field concat
    # may leave them in partial spatial ordering
    df = df.sample(frac=1).reset_index(drop=True)

    mags = df['mag_i_lsst']
    
    texps_hr = np.array([5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80])
    texs = texps_hr * 3600 #convert to seconds

    # make dictionary of redshift success models from Dey et al
    # for different exposure times
    print("make success lookup functions...")
    funcdict = {}
    mgrid = np.linspace(19.9,25.4,101)
    for t,th in zip(texs, texps_hr):
        mi = mgrid - 1.25*np.log10(t/6000)
        midparam = -1.2*mi + 28.74
        sigmi = sigma(midparam)
        fracfunc = interp1d(mgrid, sigmi, bounds_error=False, fill_value=0.0)
        funcdict[f"{th}_succ"] = fracfunc

    ntot = len(df['redshift'])
    df['randdraw'] = np.random.uniform(size=ntot)
    df['sz_success'] = np.zeros(ntot, dtype=bool)
    # set initial exposure time to 5 for all objects
    df['exptime'] = np.ones(ntot, dtype=int)*5

    print("start the actual iteration...")
    # the big loop for the redshift success
    pot_exp = []
    xpass = 0
    for i in range(16):
        chunk = df[i*chunksize:(i+1)*chunksize]
        hrchunk = int((i+1)*5)
        print(f"running {hrchunk} hour chunk")
        pot_exp.append(hrchunk)
        if i==0:
            fracfunc = funcdict['5_succ']
            mags = chunk['mag_i_lsst']
            passmask = fracfunc(mags) > chunk['randdraw']
            keep = chunk[passmask]
            keep.loc[passmask, 'sz_success'] = True
            fail = chunk[~passmask]
            #print(f"{np.sum(passmask)} successful in first chunk")

        else:
            fail['exptime'] += 5
            nrem = len(fail['redshift'])
            part = chunk[:-nrem]
            newchunk = pd.concat([fail, part])
            #print(pot_exp)
            failflag = False
            xpass = 0
            for pot in pot_exp:
                emask = newchunk['exptime'] == pot
                #print(f"{np.sum(emask)} in exp chunk {pot}")
                subchunk = newchunk[emask]
                vals = funcdict[f"{pot}_succ"](subchunk['mag_i_lsst'])
                passmask = vals > subchunk['randdraw']
                xpass += np.sum(passmask)
                #print(f"number of passes in {pot}: {np.sum(passmask)}")
                subchunk.loc[passmask, 'sz_success'] = True
                newchunk[emask].loc[passmask, 'sz_success'] = True
                newkeep = subchunk[passmask]
                keep = pd.concat([keep, newkeep])
                #print(f"\n\n Num in keep: {len(keep['redshift'])}\n\n")
                xfail = subchunk[~passmask]
                if failflag:
                    newfail = pd.concat([newfail, xfail])
                else:
                    newfail = xfail
                    failflag = True

            fail = newfail

        nfail = len(fail['redshift'])
        xtot = xpass + nfail
        #print(f"{xpass} pass, {nfail} fail, {xtot} tot for chunk")
        #print(f"{len(fail['redshift'])} failing in chunk {i}")

        if not os.path.exists(out_path):
            os.makedirs(os.path.dirname(out_path), exist_ok=True)
        if i in output_yr_chunks:
            pos = np.searchsorted(output_yr_chunks, i)
            tmpoutfile = spec_outfiles[pos]
            # tables_io.write(keep, f"DESIDEEP_{hrchunk}_success.hdf5")
            # Pretty sure this is the double the number it should be
            # given the 20k in two fields, so only write half
            tables_io.write(keep[::2], tmpoutfile)
            # combine with other spec for final output
            bigfile = pd.concat([keep[::2], odf])
            tmpbigname = big_outfiles[pos]
            tables_io.write(bigfile, tmpbigname)
            
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario", choices=["1yr", "4yr", "10yr"])
    parser.add_argument("out_path")
    args = parser.parse_args()
    main(args.scenario, args.out_path)

#python prep_deep_data.py "$scenario" "run/${combo}/deep_combined_v3.hdf5"
