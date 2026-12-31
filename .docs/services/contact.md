# Contact service

The Contact service owns reusable marker storage for service-map datasets. The
`syncmapdata` Django management command currently synchronizes only the public
toilet dataset; an external scheduler is responsible for invoking it daily.

Each configured dataset is fetched and validated as a complete GeoJSON
FeatureCollection before its stored markers are changed. Successful updates
refresh marker timestamps and restore reappearing markers. Markers absent for at
least a week are soft-deleted, never physically removed. This cleanup delay is
independent of stale-data alert timing. Dataset writes, cleanup, and their
last-success timestamp are committed together, so one dataset failure does not
undo another dataset's sync.

Stale-data alerts are configured per dataset in Django admin. Alerting is enabled
by default and uses a seven-day age threshold unless configured otherwise.
Disabling alerting suppresses only stale-data alerts; synchronization failures
are still logged. Datasets without an alert settings row use the default enabled,
seven-day behavior.

Admin dataset selection is limited to the supported datasets in `DEFAULT_DATASETS`.
The alert-settings migration creates the configuration table without adding rows.
Datasets without a settings row retain the default enabled, seven-day behavior;
create a row in admin only to customize a supported dataset's alert behavior.
Admin edits take effect on the next stale-data check.
