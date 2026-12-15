"""
Write all project and article data from Drupal to Construction Work database
"""

from logging import getLogger

from django.db import transaction
from django.utils import timezone
from requests import HTTPError

from construction_work.models.article_models import (
    Article,
    ArticleImage,
    ArticleImageSource,
)
from construction_work.models.project_models import (
    Project,
    ProjectContact,
    ProjectImage,
    ProjectImageSource,
    ProjectSection,
    ProjectSectionUrl,
    ProjectTimelineItem,
)
from core.services.image_set import ImageSetService

logger = getLogger(__name__)


def load_data(transformed_data: dict):
    project_data = transformed_data.get("projects", [])
    load_projects(project_data)

    article_data = transformed_data.get("articles", [])
    return load_articles(article_data)


def load_projects(project_data: list):

    projects_list = [get_project_object(data) for data in project_data]
    Project.objects.bulk_create(
        projects_list,
        update_conflicts=True,
        unique_fields=["drupal_id"],
        update_fields=[
            "title",
            "subtitle",
            "url",
            "coordinates_lat",
            "coordinates_lon",
            "creation_date",
            "modification_date",
            "publication_date",
            "expiration_date",
            "last_seen",
            "active",
        ],
    )

    project_objects = Project.objects.all()
    projects_dict = {project.drupal_id: project for project in project_objects}
    contacts, images, image_sources, timelines, sections, section_urls = (
        [],
        [],
        [],
        [],
        [],
        [],
    )
    for data in project_data:
        project = projects_dict.get(data.get("id"))  # This is the drupal_id now

        contacts += get_contacts(data, project)

        new_images, new_image_sources = store_image(
            data,
            project,
            image_class=ProjectImage,
            image_source_class=ProjectImageSource,
        )

        images += new_images
        image_sources += new_image_sources

        timelines += get_timeline(data, project)

        new_sections, new_section_urls = get_sections(data, project)
        sections += new_sections
        section_urls += new_section_urls

    with transaction.atomic():
        ProjectContact.objects.all().delete()
        ProjectContact.objects.bulk_create(contacts)

    with transaction.atomic():
        ProjectImage.objects.all().delete()
        ProjectImage.objects.bulk_create(images)
        ProjectImageSource.objects.bulk_create(image_sources)

    with transaction.atomic():
        ProjectTimelineItem.objects.all().delete()
        parent_ids = {}
        for tl in timelines:
            parent_ids[tl.id] = tl.parent_id
            tl.parent_id = None

        ProjectTimelineItem.objects.bulk_create(timelines)

        for tl in timelines:
            tl.parent_id = parent_ids.get(tl.id)
        ProjectTimelineItem.objects.bulk_update(timelines, ["parent_id"])

    with transaction.atomic():
        ProjectSection.objects.all().delete()
        ProjectSection.objects.bulk_create(sections)
        ProjectSectionUrl.objects.bulk_create(section_urls)


def get_project_object(data):
    timeline_data = data.get("timeline") or {}
    sections_filled = check_sections_filled(data)
    project = Project(
        drupal_id=data.get("id"),
        title=data.get("title"),
        subtitle=data.get("subtitle"),
        timeline_title=timeline_data.get("title"),
        timeline_intro=timeline_data.get("intro"),
        coordinates_lat=data.get("coordinates_lat"),
        coordinates_lon=data.get("coordinates_lon"),
        url=data.get("url"),
        creation_date=data.get("creation_date"),
        modification_date=data.get("modification_date"),
        publication_date=data.get("publication_date"),
        expiration_date=data.get("expiration_date"),
        last_seen=timezone.now(),
        # only projects with filled sections are set to active, because those are
        # the only ones that can be shown on the frontend in a proper way.
        active=sections_filled,
    )
    return project


def check_sections_filled(data):
    sections_data = data.get("sections") or {}
    for value in sections_data.values():
        if value:
            return True
    return False


def get_contacts(data, project):
    if not data.get("contacts"):
        return []
    return [ProjectContact(project=project, **c) for c in data.get("contacts")]


def get_timeline(data, project):
    timeline_data = data.get("timeline") or {}
    if not timeline_data.get("items"):
        return []
    items = []
    for position, item in enumerate(timeline_data.get("items")):
        items += get_timeline_items(item, position, project=project)
    return items


def get_timeline_items(
    timeline_data: dict,
    source_position: int,
    project: Project | None = None,
    parent: ProjectTimelineItem | None = None,
) -> list[ProjectTimelineItem]:
    parent = ProjectTimelineItem(
        title=timeline_data.get("title"),
        body=timeline_data.get("body"),
        collapsed=timeline_data.get("collapsed"),
        source_position=source_position,
        project=project,
        parent=parent,
    )
    timeline_items = [parent]
    if timeline_data.get("items"):
        for position, item in enumerate(timeline_data.get("items")):
            timeline_items += get_timeline_items(item, position, parent=parent)
    return timeline_items


def get_sections(data, project):
    sections, section_urls = [], []
    if not data.get("sections"):
        return sections, section_urls
    for section_type, value in data.get("sections").items():
        for item in value:
            section = ProjectSection(
                project=project,
                body=item.get("body"),
                type=section_type,
            )
            if title := item.get("title"):
                section.title = title
            sections.append(section)
            section_urls += [
                ProjectSectionUrl(section=section, **v) for v in item.get("links")
            ]
    return sections, section_urls


def load_articles(article_data: list) -> list[int]:
    articles, article_project_mapping = [], {}
    valid_article_data = []
    for item in article_data:
        missing_dates = [
            field
            for field in ("creation_date", "publication_date")
            if item.get(field) is None
        ]
        if missing_dates:
            logger.warning(
                f"Skipping article {item.get('id')} because required date fields "
                f"are missing: {', '.join(missing_dates)}"
            )
            continue
        valid_article_data.append(item)

    if article_data and not valid_article_data:
        return []

    project_dict = {project.drupal_id: project for project in Project.objects.all()}
    for item in valid_article_data:
        project_ids = list(item.pop("projectIds"))
        article_object = get_article_object(item)
        articles.append(article_object)

        projects = []
        for project_id in project_ids:
            proj = project_dict.get(project_id)
            if proj:
                projects.append(proj)
            else:
                logger.error(
                    f"Project ID {project_id} not found in database",
                    extra={
                        "project_id": project_id,
                        "article_id": item.get("id"),
                    },
                )
        article_project_mapping[article_object.drupal_id] = projects

    Article.objects.bulk_create(
        articles,
        update_conflicts=True,
        unique_fields=["drupal_id"],
        update_fields=[
            "active",
            "last_seen",
            "title",
            "intro",
            "body",
            "type",
            "url",
            "creation_date",
            "modification_date",
            "publication_date",
            "expiration_date",
        ],
    )

    # Projects can only be set after the articles are saved, because they are a many-to-many relationship
    articles_saved = Article.objects.filter(
        drupal_id__in=[article for article in article_project_mapping.keys()]
    )
    with transaction.atomic():
        for article in articles_saved:
            projects = article_project_mapping.get(article.drupal_id)
            article.projects.set(projects)

    articles_dict = {article.drupal_id: article for article in articles_saved}
    images, image_sources = [], []
    for data in valid_article_data:
        article = articles_dict.get(data.get("id"))
        new_images, new_image_sources = store_image(
            data,
            article,
            image_class=ArticleImage,
            image_source_class=ArticleImageSource,
        )
        images += new_images
        image_sources += new_image_sources

    with transaction.atomic():
        ArticleImage.objects.all().delete()
        ArticleImage.objects.bulk_create(images)
        ArticleImageSource.objects.bulk_create(image_sources)

    return [item.get("id") for item in valid_article_data]


def get_article_object(data):
    article = Article(
        drupal_id=data.get("id"),
        title=data.get("title"),
        intro=data.get("intro"),
        body=data.get("body"),
        type=data.get("type"),
        url=data.get("url"),
        creation_date=data.get("creation_date"),
        modification_date=data.get("modification_date"),
        publication_date=data.get("publication_date"),
        expiration_date=data.get("expiration_date"),
    )
    return article


def store_image(
    item_data, parent, image_class, image_source_class
) -> tuple[list, list]:
    """
    item_data is a dictionary containing project/article information. One of the keys should be "image" containing image details.

    the image is also a dictionary containing the following fields:
        - id: ID of the image (drupal ID)
        - url: URL of the image
        - alt: Alternative text for the image
        - description: Description of the image

    """
    image_data = item_data.get("image")
    if not image_data:
        return [], []

    try:
        image_set_data = ImageSetService().get_or_upload_from_url(
            image_data.get("url"),
            description=image_data.get("alt"),
        )
    except (HTTPError, ValueError) as e:
        logger.error(f"Error getting or uploading image: {e}")
        return [], []

    if not image_set_data.get("variants"):
        return [], []

    image = image_class(
        foreign_id=image_data.get("id"),
        image_set=image_set_data.get("id"),
        alternativeText=image_data.get("alt"),
        parent=parent,
    )

    image_sources = [
        image_source_class(
            image=image,
            uri=v["image"],
            width=v["width"],
            height=v["height"],
        )
        for v in image_set_data["variants"]
    ]
    return [image], image_sources
