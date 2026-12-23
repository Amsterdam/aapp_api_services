# Contact service

The Contact service owns reusable marker storage for service-map datasets. The
`sync_map_data` Django management command currently synchronizes only the public
toilet dataset; an external scheduler is responsible for invoking it daily.

Each configured dataset is fetched and validated as a complete GeoJSON
FeatureCollection before its stored markers are changed. Successful updates
refresh marker timestamps and restore reappearing markers. Markers absent for at
least a week are soft-deleted, never physically removed. Dataset writes, cleanup,
and their last-success timestamp are committed together, so one dataset failure
does not undo another dataset's sync. Errors are logged per dataset, including
datasets whose last successful update is over a week old.
