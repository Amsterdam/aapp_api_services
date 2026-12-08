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
- An alert within the module, typically about two days before maintenance.
- The module being offline during maintenance.

- Setting a notification-center date schedules an announcement for all registered devices. Its title is "Onderhoud", its content is the entered message, its module is the maintenance module, and its notification type is `<module>:maintenance`. No push notification is sent.
- Changing a future announcement's date or message updates the scheduled notification. Clearing a future date or deleting the maintenance announcement cancels the scheduled notification, including when announcements are deleted in bulk.
- Editing unrelated maintenance details leaves an existing notification and its recipients unchanged. If its schedule is missing, saving the maintenance creates it.
- New or changed announcement dates must be in the future. Once a notification has been sent, the module, that date, and the notification message can no longer be changed or cleared. Other maintenance details can still be edited without sending the notification again.
- All maintenance dates are optional. A notification-center announcement date requires its message, and a module notice date requires its notice text.
- An offline date does not require an app reason or fallback URL.
- Saving maintenance does not change the information stored in the Modules table.

