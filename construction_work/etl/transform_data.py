"""Transform extracted DvO data into the structures expected by the loader."""

import logging
from collections.abc import Mapping
from datetime import datetime
from typing import Any
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from django.conf import settings
from django.utils import timezone

from construction_work.etl.extract_data import (
    extract_news_and_work_paragraph_id_from_project,
)
from core.utils.dvo_utils import make_source_urls_absolute

logger = logging.getLogger(__name__)

_SECTION_MAPPING = {
    "what": "what",
    "wat": "what",
    "where": "where",
    "waar": "where",
    "when": "when",
    "wanneer": "when",
    "work": "work",
    "werk": "work",
    "werkzaamheden": "work",
    "contact": "contact",
}


_SECTION_TITLES = {
    "what": "Wat",
    "where": "Waar",
    "when": "Wanneer",
    "work": "Werk",
    "contact": "Contact",
}


def transform_data(
    extracted_data: Mapping[str, Any],
) -> dict[str, list[dict[str, Any]]]:
    """Return loader-ready projects and articles from the extracted DvO response."""
    projects = extracted_data["projects"]
    news_articles = extracted_data["news_articles"]
    work_articles = extracted_data["work_articles"]

    transformed_projects = [_transform_project(project) for project in projects]
    transformed_news_articles = _transform_articles(projects, news_articles, "news")
    transformed_work_articles = _transform_articles(projects, work_articles, "work")
    transformed_articles = _merge_article_groups(
        transformed_news_articles,
        transformed_work_articles,
    )
    return {"projects": transformed_projects, "articles": transformed_articles}


def _merge_article_groups(
    news_articles: list[dict[str, Any]],
    work_articles: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Deduplicate articles across view groups, preferring news on type conflicts."""
    articles_by_id = {}

    for article in news_articles + work_articles:
        article_id = article["id"]
        existing_article = articles_by_id.get(article_id)
        if existing_article is None:
            articles_by_id[article_id] = article
            continue

        if existing_article["type"] != article["type"]:
            logger.warning(
                f"Article {article_id} appears in both news and work views; "
                "using news type"
            )
            existing_article["type"] = "news"

        existing_article["projectIds"] = list(
            dict.fromkeys(existing_article["projectIds"] + article["projectIds"])
        )

    return list(articles_by_id.values())


def _transform_project(
    project: Mapping[str, Any],
) -> dict[str, Any]:
    """Convert a DvO project, including its content blocks, to loader fields."""

    sections = {}
    contacts = []
    timeline_items = []
    timeline_intro = None
    has_timeline = False
    coordinates = None

    raw_title = project.get("title", "")
    project_title = raw_title.split(":")[0]
    project_subtitle = _get_subtitle(raw_title)
    project_image = project.get("image", [])[0] if project.get("image") else None

    for block in _content_blocks(project):
        typename = block.get("__typename")

        if typename in ("ParagraphDdsRichText", "ParagraphDdsLinkList"):
            section_type, title, body = _transform_rich_text_block(block)
            if section_type:
                if section_type == "contact":
                    section_contacts, body = _transform_contact_content(body)
                    contacts.extend(section_contacts)
                links = (
                    _links(block.get("items", []))
                    if typename == "ParagraphDdsLinkList"
                    else []
                )
                if not body and not links:
                    continue
                section = {
                    "body": make_source_urls_absolute(body or ""),
                    "links": links,
                    "title": title,
                }
                sections.setdefault(section_type, []).append(section)

        elif typename == "ParagraphDdsProgressList":
            has_timeline = True
            timeline_items.extend(
                _transform_timeline_item(item) for item in block.get("items", [])
            )
            timeline_intro = block.get("intro") or timeline_intro

        elif (
            "mapDataset" in block or typename == "ParagraphDdsMapDataset"
        ) and coordinates is None:
            coordinates = _transform_coordinates(block)

    return {
        "id": project.get("id"),
        "title": project_title,
        "subtitle": project_subtitle,
        "url": project.get("path"),
        # there is no creation date field in the source data, so it is filled with the publication date
        "creation_date": _parse_datetime(project.get("publicationDate")),
        "modification_date": _parse_datetime(project.get("changedDate")),
        "publication_date": _parse_datetime(project.get("publicationDate")),
        # there is no expiration date field in the source data, so it is set to None
        "expiration_date": None,
        "coordinates_lat": coordinates["lat"] if coordinates else None,
        "coordinates_lon": coordinates["lon"] if coordinates else None,
        "sections": sections,
        "contacts": contacts,
        "timeline": {
            "title": "Wanneer" if has_timeline else None,
            "intro": timeline_intro,
            "items": timeline_items,
        },
        "image": {
            "id": project_image.get("id"),
            "url": construct_image_url(project_image.get("src")),
            "alt": project_image.get("alt"),
            "description": project_image.get("description"),
        }
        if project_image
        else None,
    }


def _transform_articles(
    projects: list[Mapping[str, Any]],
    articles_by_paragraph_id: Mapping[int | str, list[Mapping[str, Any]]],
    article_type: str,
) -> list[dict[str, Any]]:
    """Transform news articles and associate each with its related projects."""
    transformed_by_id = {}

    for project in projects:
        for paragraph_id_dict in extract_news_and_work_paragraph_id_from_project(
            project
        ):
            if paragraph_id_dict["type"] != article_type:
                continue
            paragraph_id = paragraph_id_dict["paragraph_id"]

            articles = articles_by_paragraph_id.get(
                paragraph_id, articles_by_paragraph_id.get(str(paragraph_id), [])
            )
            for article in articles:
                article_id = article.get("id")
                transformed = transformed_by_id.get(article_id)
                if transformed is None:
                    transformed = _transform_article(article, article_type)
                    transformed["projectIds"] = []
                    transformed_by_id[article_id] = transformed
                project_id = project.get("id")
                if project_id not in transformed["projectIds"]:
                    transformed["projectIds"].append(project_id)

    return list(transformed_by_id.values())


def _transform_article(
    article: Mapping[str, Any],
    article_type: str,
) -> dict[str, Any]:
    """Convert a DvO news article and its content to loader fields."""
    article_image = article.get("image", [])[0] if article.get("image") else None

    body = "".join(
        block.get("content") or ""
        for block in _content_blocks(article)
        if isinstance(block.get("content"), str)
    )
    tags = article.get("tag") or []
    if isinstance(tags, Mapping):
        tags = [tags]

    return {
        "id": article.get("id"),
        "title": article.get("title"),
        "intro": article.get("summaryIntroductory"),
        "body": make_source_urls_absolute(body),
        "type": article_type,
        "url": article.get("path"),
        "creation_date": _parse_datetime(article.get("publicationDate")),
        "publication_date": _parse_datetime(article.get("publicationDate")),
        "modification_date": _parse_datetime(article.get("changedDate")),
        "expiration_date": None,
        "image": {
            "id": article_image.get("id"),
            "url": construct_image_url(article_image.get("src")),
            "alt": article_image.get("alt"),
            "description": article_image.get("description"),
        }
        if article_image
        else None,
    }


def _content_blocks(item: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """Return mapping-valued content blocks from an item's grid rows."""
    blocks = []
    for grid in item.get("content", []) or []:
        if not isinstance(grid, Mapping):
            continue
        for row in grid.get("rows", []) or []:
            if not isinstance(row, Mapping):
                continue
            for block in row.get("content", []) or []:
                if isinstance(block, Mapping):
                    blocks.append(block)
    return blocks


def _transform_rich_text_block(block: Mapping[str, Any]) -> tuple[str | None, str, str]:
    """Extract a section type, heading, and body HTML from rich-text content."""
    content = block.get("content") or ""
    soup = BeautifulSoup(content, "html.parser")
    heading = soup.find(["h1", "h2", "h3", "h4", "h5", "h6"])
    heading_text = heading.get_text(" ", strip=True) if heading else ""

    section_type = _section_type(block.get("contentIndication"), heading_text)
    if heading:
        heading.decompose()
    body = "".join(str(element) for element in soup.contents).strip()
    section_title = heading_text or _SECTION_TITLES.get(section_type, "")
    return section_type, section_title, body


def _section_type(indication: Any, heading: str) -> str | None:
    """Map a DvO section indication or heading to a loader section type."""
    for value in (indication, heading):
        if isinstance(value, str) and (
            section_type := _SECTION_MAPPING.get(value.strip().lower())
        ):
            return section_type
    return None


def _links(items: Any) -> list[dict[str, str]]:
    """Extract link URLs, preferring item labels over nested link labels."""
    links = []
    for item in items or []:
        if not isinstance(item, Mapping):
            continue
        link = item.get("link")
        if not isinstance(link, Mapping):
            continue
        label = item.get("label")
        if not isinstance(label, str) or not label:
            label = link.get("label")
        url = link.get("url")
        if isinstance(label, str) and isinstance(url, str):
            links.append({"label": label, "url": url})
    return links


def _transform_contact_content(body: str) -> tuple[list[dict[str, Any]], str | None]:
    """Extract contact paragraphs and leave non-contact content in the section."""
    soup = BeautifulSoup(body, "html.parser")
    for heading in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]):
        heading.decompose()

    contacts = []

    for paragraph in soup.find_all("p"):
        anchors = paragraph.find_all("a", href=True)
        if not paragraph.find("strong") and not any(
            anchor["href"].startswith(("mailto:", "tel:")) for anchor in anchors
        ):
            continue

        name = (paragraph.find("strong") or paragraph).get_text(" ", strip=True)
        email = next(
            (
                anchor["href"].removeprefix("mailto:")
                for anchor in anchors
                if anchor["href"].startswith("mailto:")
            ),
            None,
        )
        phone = next(
            (
                anchor["href"].removeprefix("tel:")
                for anchor in anchors
                if anchor["href"].startswith("tel:")
            ),
            None,
        )
        anchor_texts = {anchor.get_text(" ", strip=True) for anchor in anchors}
        position = next(
            (
                line
                for line in paragraph.get_text("\n", strip=True).splitlines()
                if line != name
                and line not in anchor_texts
                and line.lower() != "contact"
            ),
            None,
        )
        extra = next(
            (
                line
                for line in paragraph.get_text("\n", strip=True).splitlines()
                if line != name
                and line not in anchor_texts
                and line.lower() != "contact"
                and line != position
            ),
            None,
        )
        contacts.append(
            {
                "name": name or None,
                "email": email,
                "phone": phone,
                "position": position,
                "extra": extra,
            }
        )
        paragraph.decompose()

    for wrapper in reversed(soup.find_all("div")):
        if not wrapper.get_text(strip=True) and not wrapper.find(True):
            wrapper.decompose()

    remaining_body = "".join(str(element) for element in soup.contents).strip()
    return contacts, remaining_body or None


def _transform_timeline_item(item: Mapping[str, Any]) -> dict[str, Any]:
    """Convert a progress-list item and its nested items to loader fields."""
    description = item.get("description")
    return {
        "title": item.get("title"),
        "body": make_source_urls_absolute(description)
        if description is not None
        else None,
        "collapsed": item.get("initiallyCollapsed"),
        "items": [
            _transform_timeline_item(child) for child in item.get("items", []) or []
        ],
    }


def _transform_coordinates(block: Mapping[str, Any]) -> dict[str, Any] | None:
    """Return the first point's latitude and longitude from a map block."""
    for dataset in block.get("mapDataset", []) or []:
        for point in dataset.get("pointsOfInterest", []) or []:
            location = point.get("location")
            if location:
                return {
                    "lat": location.get("latitude"),
                    "lon": location.get("longitude"),
                }
    return None


def _parse_datetime(value: str | datetime | None) -> datetime | None:
    """Parse a DvO datetime and make naive values timezone-aware."""
    if value is None:
        return None
    parsed = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    if timezone.is_naive(parsed):
        return timezone.make_aware(parsed, timezone.get_default_timezone())
    return parsed


def construct_image_url(image_source: str) -> str:
    return urljoin(settings.DVO_URL, image_source)


def _get_subtitle(title: str) -> str | None:
    """Extract the subtitle from a title string if present."""
    if not title:
        return None
    parts = title.split(":", 1)
    subtitle = parts[1] if len(parts) > 1 else None
    # delete leading space if present and capitalize
    subtitle = subtitle.lstrip().capitalize() if subtitle else None
    return subtitle
