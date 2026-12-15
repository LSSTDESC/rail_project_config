"""Concatenate the 2 survey_coord DDF files into one deep/spec file.
per scenario

"""
import argparse
import os

import numpy as np
import tables_io

import healpy as hp
import astropy.units as u
from astropy.coordinates import SkyCoord, UnitSphericalRepresentation

from preprocess import fix_nondetections, make_goldcut

PUBLIC_DIR = "/global/cfs/projectdirs/lsst/groups/PZ/data/survey_coord"
N_DDF_FILES = 2
APPLY_GOLDCUT = True


def catalog_area(ra, dec, nside=4096):
    pix = hp.ang2pix(nside, ra, dec, lonlat=True)
    n_occupied = np.unique(pix).size
    return n_occupied * hp.nside2pixarea(nside, degrees=True)

def circular_region(ra, dec, radius=1.0, ra_center=None, dec_center=None):
    """ra, dec, radius in degrees."""
    coords = SkyCoord(ra=np.asarray(ra) * u.deg, dec=np.asarray(dec) * u.deg)

    mean_vec = coords.cartesian.mean()
    sph = mean_vec.represent_as(UnitSphericalRepresentation)
    if ra_center is None and dec_center is None:
        center = SkyCoord(ra=sph.lon, dec=sph.lat)
    else:
        center = SkyCoord(ra=ra_center * u.deg, dec=dec_center * u.deg)

    in_region = coords.separation(center) <= radius * u.deg
    return center.ra.deg, center.dec.deg, in_region

def select_rows(table: dict, mask) -> dict:
    return {k: v[mask] for k, v in table.items()}

def combine(scenario: str, out_path: str) -> None:
    # if os.path.exists(out_path):
    #     print(f"{out_path} already exists, skipping")
    #     return
    print("starting combine")
    files = [tables_io.read(f"{PUBLIC_DIR}/survey_coord_sc_{scenario}_ddf_{0:02}_v3.hdf5"),
             tables_io.read(f"{PUBLIC_DIR}/survey_coord_sc_{scenario}_ddf_{1:02}_v3.hdf5"),
        # for i in range(N_DDF_FILES)
            ]
    print(f"len of ddf1 redshifts: {len(files[0]['redshift'])}")
    common_cols = set.intersection(*(set(s.keys()) for s in files))
    combined = {col: np.concatenate([s[col] for s in files]) for col in common_cols}
    combined = fix_nondetections(combined)
    if APPLY_GOLDCUT:
        combined = make_goldcut(combined, 'mag_i_lsst', 25.3)
    if not os.path.exists(out_path):
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        tables_io.write(combined, out_path)
        print(f"wrote {out_path} ({len(combined['object_id'])} objects)")
    else:
        print(f"{out_path} already exists, skipping")

    # now make versions of spec_data -- from 00 file which is arbitrarily chosen as COSMOS
    # I) area cuts
    ddf_00 = files[0]
    ddf_00 = fix_nondetections(ddf_00)
    ra = ddf_00['ra']
    dec = ddf_00['dec']
    area_deep2 = 1.5 # sq deg # DM from Sam
    area_vvds = 0.75 # sq deg # DM from Sam
    area_zcosmos = 1.7 # sq deg # https://www.eso.org/sci/observing/phase3/data_releases/zcosmos_dr3_b2.pdf
    area_cosmos = 2
    desi_deep_suffixes = ['_10_hr', '_20_hr', '_40_hr', '_80_hr']
    spec_outfiles = [out_path.replace('deep', f'spec{suffix}') for suffix in desi_deep_suffixes]

    if all(os.path.exists(f) for f in spec_outfiles):
        for f in spec_outfiles:
            print(f"{f} already exists, skipping")
        return

    # identify center of the field, then reuse
    ra_center, dec_center, is_in_region_deep2 = circular_region(ra, dec, radius=np.sqrt(area_deep2/np.pi))
    _, _, is_in_region_vvds = circular_region(ra, dec, radius=np.sqrt(area_vvds/np.pi), ra_center=ra_center-1, dec_center=dec_center-1)
    _, _, is_in_region_zcosmos = circular_region(ra, dec, radius=np.sqrt(area_zcosmos/np.pi), ra_center=ra_center+1.5, dec_center=dec_center+1.5)
    _, _, is_in_region_cosmos = circular_region(ra, dec, radius=np.sqrt(area_cosmos/np.pi), ra_center=ra_center+1.5, dec_center=dec_center+1.5)
    # is_deep = combined['VVDSf02'] | combined['zCOSMOS'] | combined['DEEP2_LSST'] | combined['COSMOS']
    is_selected_vvds = (is_in_region_vvds & ddf_00['VVDSf02'])
    is_selected_zcosmos = (is_in_region_zcosmos & ddf_00['zCOSMOS'])
    is_selected_deep2 = (is_in_region_deep2 & ddf_00['DEEP2_LSST'])
    is_selected_spec_pencil = is_selected_vvds | is_selected_zcosmos | is_selected_deep2
    is_selected_cosmos = (is_in_region_cosmos & ddf_00['COSMOS'])
    is_desi_wide = ddf_00['DESI_BGS'] | ddf_00['DESI_ELG_LOP'] | ddf_00['DESI_LRG']
    keep_for_spec_data_excl_desi_deep = is_selected_spec_pencil  | is_selected_cosmos | is_desi_wide # | (is_deep & is_in_region_deep
    keep_for_spec_data_excl_desi_deep_nocos = is_selected_spec_pencil | is_desi_wide # | (is_deep & is_in_region_deep
    ddf_00["vvds_flag"] = is_selected_vvds
    ddf_00["zcosmos_flag"]  = is_selected_zcosmos
    ddf_00["deep2_flag"] = is_selected_deep2
    ddf_00["cosmos_flag"] = is_selected_cosmos
    ddf_00["desiwide_flag"] = is_desi_wide
    # ddf_00["spec_excl_desiwide"] = keep_for_spec_data_excl_desi_deep
    ddf_00["spec_excl_desiwide"] = keep_for_spec_data_excl_desi_deep_nocos

    #spit out the spec data except desideep
    spec_nodesi_file = out_path.replace('deep', "spec_nodesi")
    specdat = {col: ddf_00[col][keep_for_spec_data_excl_desi_deep_nocos] for col in ddf_00.keys()}
    if APPLY_GOLDCUT:
        specdat = make_goldcut(specdat, 'mag_i_lsst', 25.3)
    tables_io.write(specdat, spec_nodesi_file)
    
    vvds_check = select_rows(ddf_00, is_in_region_vvds)
    vvds_check_area = catalog_area(vvds_check['ra'], vvds_check['dec'], 1024)
    print(f"vvds_check_area: {vvds_check_area}")
    
    zcosmos_check = select_rows(ddf_00, is_in_region_zcosmos)
    zcosmos_check_area = catalog_area(zcosmos_check['ra'], zcosmos_check['dec'], 1024)
    print(f"zcos_check_area: {zcosmos_check_area}")

    deep2_check = select_rows(ddf_00, is_in_region_deep2)
    deep2_check_area = catalog_area(deep2_check['ra'], deep2_check['dec'], 1024)
    print(f"deep2_check_area: {deep2_check_area}")

    
    cosmos202x_check = select_rows(ddf_00, is_in_region_cosmos)
    cosmos202x_check_area = catalog_area(cosmos202x_check['ra'], cosmos202x_check['dec'], 1024)
    print(f"cos2020_check_area: {cosmos202x_check_area}")

    
    print('survey, target area, actual area, actual count')
    print(f'vvds       {area_vvds:.2f}, {vvds_check_area:.2f}, {np.sum(is_selected_vvds):8,}')
    print(f'zcosmos    {area_zcosmos:.2f}, {zcosmos_check_area:.2f}, {np.sum(is_selected_zcosmos):8,}')
    print(f'deep2      {area_deep2:.2f}, {deep2_check_area:.2f}, {np.sum(is_selected_deep2):8,}')
    print(f'cosmos202x {area_cosmos:.2f}, {cosmos202x_check_area:.2f}, {np.sum(is_selected_cosmos):8,}')

    # print(len(is_selected_spec_pencil), len(is_desi_wide),
    #       len(spec_data_excl_desi_deep['redshift']),
    #       len(spec_data_excl_desi_deep['redshift_manyband']))
    redshift_best_excl_desi_deep = np.where(is_selected_spec_pencil, #| is_desi_wide,
                                            ddf_00['redshift'],
                                            ddf_00['redshift_manyband'])
    ddf_00['redshift_best'] = redshift_best_excl_desi_deep
    spec_data_excl_desi_deep = select_rows(ddf_00, keep_for_spec_data_excl_desi_deep)
    # spec_data_excl_desi_deep['redshift_best'] = redshift_best_excl_desi_deep
    outfile_spec_excl_desi_deep = out_path.replace('deep', f'spec')
    print(outfile_spec_excl_desi_deep)
    if APPLY_GOLDCUT:
        spec_data_excl_desi_deep = make_goldcut(spec_data_excl_desi_deep, 'mag_i_lsst', 25.3)
    tables_io.write(spec_data_excl_desi_deep, outfile_spec_excl_desi_deep)

    for i, is_desi_deep in enumerate([ddf_00[f'DESI_DEEP{suffix}'] for suffix in desi_deep_suffixes]):
        keep_for_spec_data_incl_desi_deep = is_selected_spec_pencil | is_selected_cosmos | is_desi_wide | is_desi_deep

        # spec_data_incl_desi_deep = combined[keep_for_spec_data_incl_desi_deep]

        redshift_best_incl_desi_deep = np.where(is_selected_spec_pencil | is_desi_wide | is_desi_deep,
                                                ddf_00['redshift'],
                                                ddf_00['redshift_manyband'])
        ddf_00['redshift_best'] = redshift_best_incl_desi_deep
        ddf_00["desideep_flag_{i}"] = is_desi_deep

        spec_data_incl_desi_deep = select_rows(ddf_00, keep_for_spec_data_incl_desi_deep)
        outfile_spec_incl_desi_deep = spec_outfiles[i]
        print(outfile_spec_incl_desi_deep)
        if APPLY_GOLDCUT:
            spec_data_incl_desi_deep = make_goldcut(spec_data_incl_desi_deep, 'mag_i_lsst', 25.3)
        tables_io.write(spec_data_incl_desi_deep, outfile_spec_incl_desi_deep)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario", choices=["1yr", "4yr", "10yr"])
    parser.add_argument("out_path")
    args = parser.parse_args()
    combine(args.scenario, args.out_path)
