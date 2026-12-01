# Modules Service

The modules service manages app modules, their versions, app releases, and general notifications.

## Maintenance Announcements

- For maintenance there are three different steps:
  - a notification is visible in the notification center without push. (about 1 week before maintenance)
  - a alert is visible within a module (about 2 days before maintenance).
  - the module is offline during the maintenance: information is shown.
- The behaviour described above can be set in the Maintenance admin page.
- Each maintenance date keeps its calendar picker, with a time picker that allows
  any hour and minute.
- Saving maintenance does not change the information stored in the Modules table.
