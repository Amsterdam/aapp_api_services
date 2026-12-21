# Construction Work

## Purpose of the service

The Construction Work service helps Amsterdam residents find information about construction and road works, follow projects that matter to them, and receive updates. It also gives authorized city staff and project publishers a way to manage project warnings.

## Main business rules
- Users can browse and search active, public projects by title or subtitle.
- Hidden projects and projects without usable descriptions are not publicly displayed.
- Users can follow or unfollow projects on a device. A device can also remove all of its Construction Work data.
- Project lists can be ordered using a device's followed projects and its location. When a location is provided, nearby projects are prioritized; followed projects with recent content are prioritized above other followed projects.
- Project news, road-work articles, and warnings appear as project updates. Recent updates are shown with project details; update lists can be filtered by project and sorted.
- Project and article content is periodically imported from the city's DvO source. Missing projects are deactivated; inactive, non-hidden projects unseen for five days are removed. Missing articles are deactivated.
- Timeline items, including nested siblings, follow the order supplied by DvO.
- Project section links prefer the DvO item label, falling back to the nested link label when the item label is missing, empty, or not a string.
- DvO requests affected by rate limiting (HTTP 429), server errors (HTTP 500-599), or connection/time-out errors are retried with backoff, up to three attempts in total.
- Relative image URLs in `<source srcset>` and `<img src>` attributes in imported project sections, articles, and timeline descriptions are resolved against the DvO host, configured through `DVO_URL` (default: `https://dvo.amsterdam.nl`). Existing absolute URLs are preserved.
- Contact details are extracted separately from contact-section content. Empty sections left after extraction are omitted; remaining text and media are preserved.
- Editors manage publishers and assign them to projects. Publishers can manage warnings only for assigned projects; editors have broader access. Authorized publishers and editors can create or update warnings (with images).
- Warnings and newly imported articles can trigger push notifications to devices following the associated project.

## Non-standard architectural decisions

- Construction Work combines two content paths: project and article details are synchronized from DvO, while warnings are created by authorized staff and publishers within the service.
- The ETL does not fail for a single failing project/article. An error will be logged, but the pipeline continues with projects that can be loaded.
- Imported articles without an ID are skipped. A warning includes their title and path when available.

