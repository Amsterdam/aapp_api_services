from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase

from core.utils.dvo_utils import DvORequestError
from news.management.commands import runnewsetl


class RunNewsETLTest(SimpleTestCase):
    def test_run_news_etl_stops_when_no_articles_are_extracted(self):
        with (
            patch.object(runnewsetl, "get_all_drupal_news", return_value=[]) as extract,
            patch.object(runnewsetl, "transform") as transform,
        ):
            call_command("runnewsetl")

        extract.assert_called_once_with()
        transform.assert_not_called()

    def test_run_news_etl_passes_raw_drupal_nodes_to_transform(self):
        extracted_nodes = [
            {"__typename": "News", "id": 123, "title": "A news article"},
        ]
        with (
            patch.object(
                runnewsetl,
                "get_all_drupal_news",
                return_value=extracted_nodes,
            ) as extract,
            patch.object(runnewsetl, "transform", return_value=[]) as transform,
        ):
            call_command("runnewsetl")

        extract.assert_called_once_with()
        transform.assert_called_once_with(extracted_nodes)

    def test_run_news_etl_stops_when_extraction_fails(self):
        request_error = DvORequestError("A later page failed")
        with (
            patch.object(
                runnewsetl,
                "get_all_drupal_news",
                side_effect=request_error,
            ) as extract,
            patch.object(runnewsetl, "transform") as transform,
            patch.object(runnewsetl.data_loader, "load") as load,
            patch.object(runnewsetl, "garbage_collect_unseen_articles") as cleanup,
            self.assertRaises(DvORequestError) as error,
        ):
            call_command("runnewsetl")

        self.assertIs(error.exception, request_error)
        extract.assert_called_once_with()
        transform.assert_not_called()
        load.assert_not_called()
        cleanup.assert_not_called()
