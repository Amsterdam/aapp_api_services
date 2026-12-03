# News

The news service provides municipal news and liveblogs for the Amsterdam App.
Content comes from the municipal website (Drupal/DvO).

## Articles

- Readers can browse general news, highlights, liveblogs, or news for a district.
- Website tags determine these categories. An article can belong to several.
- Lists are paginated and show the most recently published articles first.
- Article details include text, images, and a link to the original page.

## Content updates

Content is imported and stored locally, so readers do not depend on a live connection to the website. Imports update existing articles and add new ones. Articles missing required information are skipped and logged.

When cleanup is enabled, articles no longer present in the import are hidden. An empty or entirely invalid import does not trigger cleanup.

## Liveblogs and notifications

- Active liveblogs are checked separately for updates.
- Messages are shown in chronological order, with titles, timestamps, and rich text.
- Each message can have one image, including alternative text and a caption.
- Until blog publication dates are available, the last-changed date is used instead.
- When notifications are enabled, a newly active liveblog triggers a start notification.
- Readers can follow a liveblog on their device to receive notifications for new messages. Changes to existing messages do not trigger notifications.
- Readers can unfollow a liveblog or remove all their device's follow subscriptions.
