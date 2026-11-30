#!/usr/bin/env python
"""
One-off: repoint dangling mesh="fvcom_mesh" attributes in the Casco Icechunk store at the
UGRID mesh_topology variable. Metadata only; no chunk data or references change.

Credentials come from the standard AWS_* environment variables (set by the GitHub Action).
Usage: fix_casco_mesh_attrs.py [--apply]     (dry run without --apply)
"""
import os
import sys

import icechunk
import zarr

BUCKET = "ocean-icechunks"
PREFIX = "neracoos-necofs-casco/icechunk/casco_ocean_forecast"
ENDPOINT = "https://data.source.coop"
NETCDF_URL_PREFIX = "s3://ocean-icechunks/neracoos-necofs-casco/netcdf/"
OLD, NEW = "fvcom_mesh", "mesh_topology"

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

fixed = []
for name, arr in root.arrays():
    if arr.attrs.get("mesh") == OLD:
        fixed.append(name)
        if apply:
            arr.attrs["mesh"] = NEW
print(f"{'Fixed' if apply else 'Would fix'} {len(fixed)} variables: {', '.join(fixed)}")

if apply and fixed:
    snap = session.commit(f"Point mesh attribute of {len(fixed)} variables at {NEW} (was dangling {OLD})")
    print("Committed", snap)
