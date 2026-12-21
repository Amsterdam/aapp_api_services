from copy import deepcopy

from django.test import TestCase, override_settings

from news.etl.transform_data import (
    get_article_properties,
    get_body_from_content,
    get_liveblog_messages,
    transform,
)
from news.tests.mock_data.all_news import (
    BLOG_ARTICLE_368,
    NEWS_ARTICLE_396,
    NEWS_ARTICLE_426,
)


class TransformDataTest(TestCase):
    def test_transform_skips_articles_missing_required_fields(self):
        article = {
            "id": 123,
            "__typename": "News",
            "title": "A title",
            "publicationDate": "2026-11-01T13:00:00Z",
            "changedDate": "2026-11-06T09:00:00Z",
            "path": "https://example.com/article",
        }
        required_fields = ("id", "title", "changedDate", "publicationDate", "path")
        incomplete_articles = [{**article, field: None} for field in required_fields]

        with self.assertLogs("news.etl.transform_data", level="WARNING") as logs:
            transformed = transform([*incomplete_articles, article])

        self.assertEqual([item["foreign_id"] for item in transformed], [123])
        self.assertEqual(
            [record.missing_fields for record in logs.records],
            [[field] for field in required_fields],
        )

    def test_transform_processes_blog_without_publication_date(self):
        article = {
            "id": 124,
            "__typename": "Blog",
            "title": "A blog title",
            "changedDate": "2026-11-06T09:00:00Z",
            "path": "https://example.com/blog",
        }

        transformed = transform([article])

        self.assertEqual([item["foreign_id"] for item in transformed], [124])

    def test_get_article_properties(self):
        tags = [
            {"id": 531, "name": "Nieuws — Nieuws"},
            {"id": 436, "name": "Nieuws"},
            {"id": 1624, "name": "Some Tag"},
        ]

        properties = get_article_properties(tags, type="Blog")

        self.assertEqual(properties["in_all_news"], True)
        self.assertEqual(properties["is_liveblog"], True)
        self.assertEqual(properties["is_district"], False)
        self.assertEqual(properties["district"], None)

    def test_get_article_properties_with_district_tag(self):
        tags = [
            {"id": 779, "name": "Nieuws stadsdeel Noord"},
            {"id": 1656, "name": "Nieuws stadsdeel Noord"},
        ]
        properties = get_article_properties(tags, type="News")

        self.assertEqual(properties["in_all_news"], False)
        self.assertEqual(properties["is_liveblog"], False)
        self.assertEqual(properties["is_district"], True)
        self.assertEqual(properties["district"], "noord")

    def test_articles_both_in_all_news_and_district(self):
        tags = [
            {"id": 531, "name": "Nieuws — Nieuws"},
            {"id": 123, "name": "Nieuws"},
            {"id": 1663, "name": "Nieuws stadsdeel West"},
            {"id": 827, "name": "01 Eindredacteur - Nieuws"},
        ]
        properties = get_article_properties(tags, type="News")

        self.assertEqual(properties["in_all_news"], True)
        self.assertEqual(properties["is_liveblog"], False)
        self.assertEqual(properties["is_district"], True)
        self.assertEqual(properties["district"], "west")

    def test_get_body_from_content(self):
        content = NEWS_ARTICLE_426["content"]
        body = get_body_from_content(content, foreign_id=426)
        self.assertIn(
            "Sportclubs, sportscholen en buurtinitiatieven organiseren tijdens deze 10 dagen gratis activiteiten in Oost",
            body,
        )

    def test_get_body_from_content_with_empty_content(self):
        content = []
        body = get_body_from_content(content, foreign_id=0)
        self.assertEqual(body, "")

    def test_get_body_from_content_with_multiple_content_blocks(self):
        content = NEWS_ARTICLE_396["content"]
        body = get_body_from_content(content, foreign_id=396)
        self.assertIn(
            "Met de campagne Sterker vanaf de start willen we ouders betrouwbare en begrijpelijke informatie over vaccineren geven.",
            body,
        )

    @override_settings(DVO_URL="https://dvo.example.test")
    def test_get_body_from_content_makes_source_srcset_urls_absolute(self):
        content = [
            {
                "rows": [
                    {
                        "content": [
                            {
                                "content": (
                                    '<picture><source srcset="/sites/default/files/'
                                    'small.jpg?itok=small 1x" media="all">'
                                    '<source srcset="/sites/default/files/large.jpg'
                                    '?itok=large 1x"></picture>'
                                )
                            }
                        ]
                    }
                ]
            }
        ]

        body = get_body_from_content(content, foreign_id=426)

        self.assertIn(
            'srcset="https://dvo.example.test/sites/default/files/small.jpg'
            '?itok=small 1x"',
            body,
        )
        self.assertIn(
            'srcset="https://dvo.example.test/sites/default/files/large.jpg'
            '?itok=large 1x"',
            body,
        )

    def test_get_liveblog_messages(self):
        blog_entries = BLOG_ARTICLE_368.get("blogEntries", [])
        liveblog_messages = get_liveblog_messages(blog_entries)
        self.assertIsInstance(liveblog_messages, list)
        self.assertEqual(len(liveblog_messages), len(blog_entries))

    @override_settings(DVO_URL="https://dvo.example.test")
    def test_transform_blog(self):
        article = deepcopy(BLOG_ARTICLE_368)

        transformed = transform([article])

        self.assertEqual(
            transformed,
            [
                {
                    "foreign_id": 368,
                    "type": "Blog",
                    "title": "Demo | 01-10-2026 | Liveblog",
                    "article_body": "",
                    "summary": BLOG_ARTICLE_368["summaryShort"],
                    "intro": None,
                    "in_all_news": False,
                    "is_highlight": False,
                    "is_liveblog": True,
                    "is_district": False,
                    "district": None,
                    "url": "https://dvo.acc.amsterdam.nl/demo-01-10-2026-liveblog",
                    "creation_datetime": "2026-11-01T08:27:17",
                    "modification_datetime": "2026-11-01T08:27:17",
                    "publication_datetime": "2026-11-01T08:27:17",
                    "expiration_datetime": None,
                    "image": {
                        "url": "https://dvo.example.test/sites/default/files/pages/1076640/muurkunst-camuslaan.jpg",
                        "alt": "muurkunst camuslaan",
                        "description": None,
                    },
                    "is_active_liveblog": False,
                    "liveblog_messages": [
                        {
                            "title": "Derde liveblog bericht",
                            "creation_datetime": "2026-10-27T10:38:47",
                            "body": '<p class="dds-paragraph">Nulla mauris sem.</p>',
                            "image": {
                                "url": "https://dvo.example.test/sites/default/files/2026-09/some-image.png",
                                "alt": "Historische foto ...gracht",
                                "description": "Bijschrift Historische foto ...gracht",
                            },
                        },
                        {
                            "title": "Tweede liveblog bericht",
                            "creation_datetime": "2026-10-05T15:03:50",
                            "body": '<p class="dds-paragraph">Cras enim ipsum.</p>',
                            "image": None,
                        },
                        {
                            "title": "Eerste liveblog bericht",
                            "creation_datetime": "2026-10-05T15:02:55",
                            "body": (
                                '<p class="dds-paragraph">Lorem ipsum.\u00a0</p>'
                                '<p class="dds-paragraph"><strong>Dikgedrukt</strong></p>'
                                '<p class="dds-paragraph">Morbi bibendum.</p>'
                            ),
                            "image": {
                                "url": "https://dvo.example.test/sites/default/files/pages/775631/other-image.jpg",
                                "alt": "some image",
                                "description": None,
                            },
                        },
                    ],
                }
            ],
        )

    @override_settings(DVO_URL="https://dvo.example.test")
    def test_get_liveblog_messages_with_separate_rich_text_and_media_blocks(self):
        entry = deepcopy(BLOG_ARTICLE_368["blogEntries"][0])
        first_image = entry["content"][1]
        second_image = deepcopy(BLOG_ARTICLE_368["blogEntries"][2]["content"][1])
        entry["content"] = [
            first_image,
            {"content": '<div class="dds-prose"><p>First &amp; second</p></div>'},
            {"content": None},
            {"content": '<div class="dds-prose"><p><strong>Third</strong></p></div>'},
            second_image,
        ]

        messages = get_liveblog_messages([entry])

        self.assertEqual(
            messages,
            [
                {
                    "title": "Derde liveblog bericht",
                    "creation_datetime": "2026-10-27T10:38:47",
                    "body": "<p>First &amp; second</p><p><strong>Third</strong></p>",
                    "image": {
                        "url": "https://dvo.example.test/sites/default/files/2026-09/some-image.png",
                        "alt": "Historische foto ...gracht",
                        "description": "Bijschrift Historische foto ...gracht",
                    },
                }
            ],
        )

    @override_settings(DVO_URL="https://dvo.example.test")
    def test_get_liveblog_messages_makes_rich_text_image_urls_absolute(self):
        entry = {
            "title": "Liveblog update",
            "dateTime": "2026-11-06T09:00:00Z",
            "content": [
                {
                    "content": (
                        '<div><picture><source srcset="/sites/default/files/small.jpg 1x, '
                        '/sites/default/files/large.jpg 2x"><img '
                        'src="/sites/default/files/image.jpg"></picture></div>'
                    )
                }
            ],
        }

        message = get_liveblog_messages([entry])[0]

        self.assertIn(
            'srcset="https://dvo.example.test/sites/default/files/small.jpg 1x, '
            'https://dvo.example.test/sites/default/files/large.jpg 2x"',
            message["body"],
        )
        self.assertIn(
            'src="https://dvo.example.test/sites/default/files/image.jpg"',
            message["body"],
        )
