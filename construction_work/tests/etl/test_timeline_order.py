from unittest import mock

from django.test import TestCase

from construction_work.etl.load_data import load_projects
from construction_work.etl.transform_data import transform_data
from construction_work.models.project_models import Project, ProjectTimelineItem
from construction_work.serializers.project_serializers import (
    ProjectExtendedWithFollowersSerializer,
)


class TimelineOrderTestCase(TestCase):
    def test_graphql_sibling_order_survives_load_and_refresh(self):
        source_items = [
            {
                "title": "2030",
                "initiallyCollapsed": True,
                "items": [
                    {"title": "Z", "items": [{"title": "Y"}, {"title": "B"}]},
                    {"title": "A"},
                    {"title": "M"},
                ],
            },
            {
                "title": "2020",
                "initiallyCollapsed": False,
                "items": [{"title": "Q"}, {"title": "C"}],
            },
            {"title": "2025", "initiallyCollapsed": True},
        ]
        progress_list = {
            "__typename": "ParagraphDdsProgressList",
            "items": source_items,
        }
        source_project = {
            "id": 1454,
            "title": "Timeline project",
            "path": "https://example.invalid/project",
            "publicationDate": "2026-01-01T00:00:00Z",
            "changedDate": "2026-01-01T00:00:00Z",
            "content": [{"rows": [{"content": [progress_list]}]}],
        }

        for refresh in (False, True):
            with self.subTest(refresh=refresh):
                if refresh:
                    source_items.reverse()
                    source_items[-1]["items"].reverse()
                transformed = transform_data(
                    {
                        "projects": [source_project],
                        "news_articles": {},
                        "work_articles": {},
                    }
                )
                load_projects(transformed["projects"])
                project = Project.objects.get(drupal_id=1454)

                # Make unordered reads deterministically differ from source order,
                # without relying on UUIDs, insertion order, or a query plan.
                with mock.patch.object(
                    ProjectTimelineItem._meta, "ordering", ["title"]
                ):
                    timeline = ProjectExtendedWithFollowersSerializer().get_timeline(
                        project
                    )

                self.assertEqual(
                    self.title_tree(timeline["items"]), self.title_tree(source_items)
                )
                self.assertEqual(
                    [item["progress"] for item in timeline["items"]],
                    ["done", "active", "planned"],
                )

    def title_tree(self, items: list[dict]) -> list[tuple]:
        return [
            (item["title"], self.title_tree(item.get("items", []))) for item in items
        ]
