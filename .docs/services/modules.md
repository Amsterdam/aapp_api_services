# Modules Service

The modules service manages app modules, their versions, app releases, and
general notifications.

## Maintenance Announcements

- Maintenance records belong to a canonical module; its slug identifies the
  affected module. Multiple records may refer to the same module. A module
  referenced by maintenance cannot be deleted.
- Administrators can create and edit the notification-center announcement,
  module notice, and module offline datetimes independently. Each datetime is
  optional; no chronological ordering is enforced.
- Each record contains a required notification-center message and module notice
  text, an optional fallback URL and app reason, and a button label.
- Saving maintenance does not change the module's stored status, fallback URL,
  app reason, or button label.
- These records only store information. They do not create, update, schedule, or
  send notifications, override release responses, or expose a public maintenance
  API.
