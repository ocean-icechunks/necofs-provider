#!/usr/bin/env python
"""
One-off: add CF status-flag metadata to the Casco Icechunk store so clients can mask dry/land nodes.
wet_nodes / wet_cells get flag_values=[0, 1], flag_meanings="dry wet"; every time-varying node
variable gets ancillary_variables="wet_nodes", every time-varying element variable "wet_cells".
Metadata only. Credentials come from the AWS_* environment variables.
Usage: add_casco_wetdry_attrs.py [--apply]     (dry run without --apply)
"""
import os
import sys

import icechunk
import zarr

BUCKET = "ocean-icechunks"
PREFIX = "neracoos-necofs-casco/icechunk/casco_ocean_forecast"
ENDPOINT = "https://data.source.coop"
NETCDF_URL_PREFIX = "s3://ocean-icechunks/neracoos-necofs-casco/netcdf/"
FLAGS = {"wet_nodes": "node", "wet_cells": "nele"}

apply = "--apply" in sys.argv

storage = icechunk.s3_storage(
    bucket=BUCKET, prefix=PREFIX, region="us-west-2", endpoint_url=ENDPOINT, force_path_style=True,
    access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
    secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
    session_token=os.environ.get("AWS_SESSION_TOKEN"),
)
config = icechunk.RepositoryConfig.default()
config.set_virtual_chunk_container(
    icechunk.VirtualChunkContainer(
        url_prefix=NETCDF_URL_PREFIX,
        store=icechunk.s3_store(region="us-west-2", endpoint_url=ENDPOINT, anonymous=True,
                                s3_compatible=True, force_path_style=True),
    )
)
repo = icechunk.Repository.open(
    storage, config,
    authorize_virtual_chunk_access=icechunk.containers_credentials(
        {NETCDF_URL_PREFIX: icechunk.s3_anonymous_credentials()}
    ),
)
session = repo.writable_session("main")
root = zarr.open_group(session.store, mode="r+")

arrays = dict(root.arrays())
changes = []
for flag, loc in FLAGS.items():
    if flag not in arrays:
        continue
    changes.append((flag, {"flag_values": [0, 1], "flag_meanings": "dry wet"}))
    for name, arr in arrays.items():
        dims = arr.metadata.dimension_names or ()
        if name not in (flag, "inundation_cells") and "time" in dims and loc in dims:
            changes.append((name, {"ancillary_variables": flag}))

for name, attrs in changes:
    print(("Set" if apply else "Would set"), name, attrs)
    if apply:
        arrays[name].attrs.update(attrs)

if apply and changes:
    snap = session.commit("Add CF flag_values/flag_meanings to wet_nodes/wet_cells and ancillary_variables to masked variables")
    print("Committed", snap)
