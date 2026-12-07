# Modules Service

The modules service provides the Amsterdam App with its module catalogue, release composition and lifecycle information, Mijn Amsterdam themes, and general notifications. It also holds planned maintenance information for individual modules.

## Module Catalogue and Availability

- Each app module has a stable identifier and versioned presentation details, such as its title, description, and icon.
- A module can be active or inactive across the app, and its status can also differ in a particular app release. A module is available only when both statuses are active.
- Inactive modules and release-specific module entries require a reason that can be shown in the app. A fallback link and its button label can also be provided.

## App Releases

- A release is a versioned, ordered set of module versions, with release notes and lifecycle dates.
- Module versions use a three-part numeric version (for example, `1.2.3`), and a release cannot include multiple versions of the same module.
- A release can be retrieved by its version or as the latest release, which is selected by version number. Published releases determine the latest version eligible for update notifications.
- The published date marks when a release stops being a pre-release; the deprecated date signals that users should update; and the unpublished date marks when users must update before continuing to use the app.
- Mijn Amsterdam themes are provided for a selected release separately from the general module list. Only themes with relevant content are included. Note: these themes are not yet used in the frontend.

## General Notifications

- General notifications can be scheduled with a title and message, and may link either to a URL or an in-app destination, but not both.
- Notifications are test notifications by default and target registered test devices. A confirmed non-test notification targets all devices.
- A notification cannot be changed or deleted after its scheduled send time has passed.

## Maintenance Announcements

Maintenance information can describe three planned stages:

- A notification-center announcement, typically about one week before maintenance.
- A notice within the module, typically about two days before maintenance.
- The module being offline during maintenance.

The stage dates determine when maintenance is reflected by the public release GET (`/release/<version>` and `/release/latest`). Starting at the earliest configured stage date, populated maintenance reason, fallback URL, and button label values override their corresponding module fields in that response. At the offline date, the module's response status becomes inactive. The preannouncement is therefore visible from its scheduled notification-center date.

- Each stage date is optional. An announcement date requires announcement text, and a module-notice date requires notice text.
- An offline date does not require a reason or fallback link.
- Empty maintenance values leave the existing response fields unchanged. Genuinely inactive modules and release entries are not overridden, and release-specific fields are unchanged.
- These are response-only overrides: they do not change the stored module or release availability settings. Setting `deleted` ends/deactivates the maintenance announcement and restores the normal release response.
- Only one non-deleted maintenance record with a configured stage date may exist per module. Mark the previous record deleted before scheduling another maintenance for that module.
