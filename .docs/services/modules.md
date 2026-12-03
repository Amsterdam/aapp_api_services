# Modules Service

The modules service manages app modules, their versions, app releases, and general notifications.

## Maintenance Announcements

- For maintenance there are three different steps:
  - a notification is visible in the notification center without push. (about 1 week before maintenance)
  - a alert is visible within a module (about 2 days before maintenance).
  - the module is offline during the maintenance: information is shown.
- Setting a notification-center date schedules an announcement for all registered devices. Its title is "Onderhoud", its content is the entered message, its module is the maintenance module, and its notification type is `<module>:maintenance`. No push notification is sent.
- Changing a future announcement's date or message updates the scheduled notification. Clearing a future date or deleting the maintenance announcement cancels the scheduled notification, including when announcements are deleted in bulk.
- New or changed announcement dates must be in the future. Once the saved notification date has passed, neither that date nor the notification message can be changed or cleared. Other maintenance details can still be edited without sending the notification again.
- Module alerts and offline transitions are later passed to the frontend.
- Each maintenance date keeps its calendar picker, with a time picker that allows any hour and minute.
- All maintenance dates are optional. A notification-center announcement date requires its message, and a module notice date requires its notice text.
- An offline date does not require an app reason or fallback URL.
- Saving maintenance does not change the information stored in the Modules table.
