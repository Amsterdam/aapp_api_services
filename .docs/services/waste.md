# Waste

## Purpose and notification targeting

The Waste service delivers collection reminders and publisher-created notifications to devices registered for an address. Manual notifications can target selected collection routes, a four-digit postal area, or both. Route and postal-area data are refreshed from Afvalwijzer for every registered BAG number-designation ID; this refresh is separate from notification creation and delivery.

The model stores a four-digit `postal_area`, not the complete postcode. A successful refresh replaces stored values only when the upstream response supplies a usable value. Missing addresses, blank fields, unusable data, and failed requests leave existing values unchanged.

## Refresh operation

Run the refresh as a command in a waste-configured application runtime:

```shell
python manage.py updatewastedevices
```

The command deduplicates registered BAG IDs across devices, fetches them in sequential batches and follows every response page sequentially. Every matching device row is updated, including rows that already have route or postal data. Request timeouts receive the initial attempt plus three retries. Individual failed batches or address updates are logged while the command continues and reports a summary; handled update failures do not produce a failing exit status. Operations must monitor the command logs and summary rather than relying on exit status alone.

Registration/address changes are included at the next refresh. The command needs the Waste Django settings, access to the notification database containing registered devices, and the configured Afvalwijzer endpoint (`WASTE_GUIDE_URL`). Environments that require upstream authentication must also provide `WASTE_GUIDE_API_KEY`.

Nightly scheduling is owned and configured outside this repository. The external scheduler should invoke `python manage.py updatewastedevices` with production Waste settings (currently `DJANGO_SETTINGS_MODULE=waste.settings.otap`) and the required database and Afvalwijzer configuration. Schedule activation, exact run time, monitoring/alerting and preventing overlapping runs are external operational responsibilities.

For an authorized development environment only, the command can be run with:

```shell
SERVICE_NAME=waste docker compose run --rm dev python manage.py updatewastedevices
```

This is a data-changing operation; do not run it against an environment unless that refresh is authorized.
