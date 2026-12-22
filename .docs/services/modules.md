# Modules Service

The modules service provides the Amsterdam App with its module catalogue, release composition and lifecycle information, Mijn Amsterdam themes, and general notifications. It also holds planned maintenance information for individual modules.

## Module Catalogue and Availability

- Each app module has a stable identifier and versioned presentation details, such as its title, description, and icon.
- Release responses include an `isNew` flag for each module, controlled in the admin, so the app can show a 'nieuw' label in the module overview.
- A module can be active or inactive across the app, and its status can also differ in a particular app release. A module is available only when both statuses are active.
- Inactive modules and release-specific module entries require a reason that can be shown in the app. A fallback link and its button label can also be provided.

## App Releases

- A release is a versioned, ordered set of module versions, with release notes and lifecycle dates.
- Module versions use a three-part numeric version (for example, `1.2.3`), and a release cannot include multiple versions of the same module.
- A release can be retrieved by its version or as the latest release, which is selected by version number. Published releases determine the latest version eligible for update notifications.
- The published date marks when a release stops being a pre-release; the deprecated date signals that users should update; and the unpublished date marks when users must update before continuing to use the app.
- Mijn Amsterdam themes are provided for a selected release separately from the general module list. Only themes with relevant content are included. Note: these themes are not yet used in the frontend.

## Announcements

- Announcements are managed in the admin and included in a release response when their active interval contains the current time.
- An announcement can be tied to one release or apply to all releases when no release is selected.
- The response includes the announcement ID, configured content, optional icon, required deeplink, active dates, and integer `sortOrder` (configured as `sort_order` in the backend). Lower values appear first; negative values are allowed.
- A deeplink and its link label are required. The admin validates in-app links against the supported `amsterdam://` format; `amsterdam://new-feature` also requires HTML content. Database constraints reject missing labels and missing required HTML even when saving outside the admin.

## General Notifications

- General notifications can be scheduled with a title and message, and may link either to a URL or an in-app destination, but not both.
- Notifications are test notifications by default and target registered test devices. A confirmed non-test notification targets all devices.
- A notification cannot be changed or deleted after its scheduled send time has passed.

## Maintenance Announcements

Maintenance information can describe three planned stages:

- A notification-center announcement, typically about one week before maintenance.
- An alert within the module, typically about two days before maintenance.
- The module being offline during maintenance.

For an active maintenance record (not is_deleted):
- when the module_alert_at is in the past, alerts are added to the `/release/<version>` response
- During the alert stage, the existing app reason, fallback URL, and button label remain unchanged. Maintenance overrides these values only once the module is offline.
- when the module_offline_at is in the past, status, moduleStatus, app reason, fallback URL and button label are overwritten for the specific module in `/release/<version>` endpoint

- Each stage date is optional. An notification date requires notification body and title, and a module-alert date requires alert title and body.
- An offline date does not require a reason or fallback link.
- Empty maintenance values retain the existing information. Already inactive modules and release entries are not overridden, and release-specific information is unchanged.
- Overrides only affect release responses; stored module settings remain unchanged. Deactivated maintenance no longer affects the response.
- Multiple maintenance records can apply to the same module.

If there are multiple (for the example below 2) active maintenance records for the same module. The following behaviour is enforced:
- If the module is not offline, but the two maintenance records both have a module alert date in the past: show both alerts.
- If one of the active maintenance records has a offline date in the past, the module will be offline
- If both of the active maintenance records have an offline date in the past, one is selected without additional prioritization.

- Announcements go to all registered devices in the notification center, without push notifications.
- Until one minute before delivery, editing announcement details updates the schedule; clearing the date or deleting maintenance cancels it, including bulk deletion.
- From that cutoff onward, the announcement's date, title and message cannot change. The module cannot change after creation. Invalid edits show validation errors, including stale forms and edits crossing the cutoff while saving; rejected edits are not saved.
- Other maintenance details remain editable without resending the announcement or changing its recipients. Missing schedules are restored only before the cutoff.
- New or changed announcement dates must be more than one minute ahead when saving. A scheduled announcement or alert requires a title and body containing non-whitespace text.
