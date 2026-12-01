# Modules Service

The modules service manages app modules, their versions, app releases, and general notifications.

## Maintenance Announcements

- For maintenance there are three different steps:
  - a notification is visible in the notification center without push. (about 1 week before maintenance)
  - a alert is visible within a module (about 2 days before maintenance).
  - the module is offline during the maintenance: information is shown.
- The stages above describe the intended workflow. The Maintenance admin page currently only stores their dates and content; automatic notifications will be implemented later on, module alerts and offline transitions are later passed to the frontend.
- Each maintenance date keeps its calendar picker, with a time picker that allows any hour and minute.
- All maintenance dates are optional. A notification-center announcement date8 requires its message, and a module notice date requires its notice text.
- An offline date does not require an app reason, fallback URL, or button label.
- Saving maintenance does not change the information stored in the Modules table.
