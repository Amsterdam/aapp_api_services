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

Maintenance can have three optional stages: a notification-center notification (typically one week ahead), an in-module alert (typically two days ahead), and the module going offline. All announcement dates should be in the future. Notification date requires a title and body; alert date also requires a title and body. An offline date needs no reason or fallback link.

- A notification-center date schedules an notification for all registered devices, without a push notification. Before the notification is locked, changing its date or message updates the scheduled notification, and clearing the date cancels it. Unrelated edits preserve the notification and recipients; saving creates a missing schedule only before the notification is locked. Deleting the maintenance (including in bulk) cancels its schedule.
- The module cannot be changed after a maintenance record is created. Attempts to change it are rejected with a validation error rather than silently ignored.
- From one minute before the scheduled notification time onward, the admin locks the notification's date, title, and message. Other maintenance details remain editable and do not resend it.
- Attempts to change locked notification details are rejected with a form error, including submissions from a form opened before the lock took effect or edits that reach the lock after initial validation. Rejected edits are not saved, and other submitted details remain available in the form. Unchanged notification details do not prevent saving other maintenance changes.
- A new or changed notification date must be more than one minute in the future, including at the final check before saving. Invalid dates produce a visible field error and do not lock an otherwise editable form or change the saved schedule. Readonly fields reflect the saved maintenance record, not rejected input.
- Active maintenance records affect only `/release/<version>` responses, not stored module settings; deleted records have no effect. Once an alert date has passed, its alert is included. Existing app reason, fallback URL, and button label remain until the module goes offline, when maintenance overrides status, `moduleStatus`, reason, fallback URL, and button label for that module.
- Empty maintenance values retain existing information. Already-inactive modules and release entries are not overridden, and release-specific information remains unchanged.
- Multiple active records may apply to one module: alerts from each record are shown while it is online; any record reaching its offline stage makes the module offline. If several records are offline, one is applied without further prioritization.
