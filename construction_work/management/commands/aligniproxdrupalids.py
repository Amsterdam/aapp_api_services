import csv
import logging
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from construction_work.models.project_models import Project

logger = logging.getLogger(__name__)

CSV_FILE_PATH = Path(__file__).resolve().parents[1] / "projects_dvo_iprox.csv"


class Command(BaseCommand):
    """Align iprox and drupal IDs for construction work projects"""

    help = "Align iprox and drupal IDs for construction work projects"

    def handle(self, *args, **kwargs):

        # get all projects from Database
        projects = Project.objects.all()
        logger.info(f"Retrieved {projects.count()} projects from the database")

        # get all ID pairs from the Excel file
        id_pairs = self.read_id_mapping_file()
        logger.info(f"Retrieved {len(id_pairs)} ID pairs from the Excel file")

        for project in projects:
            # find id pair where iprox_id matches the project's iprox_id
            drupal_id = id_pairs.get(str(project.foreign_id))
            if drupal_id:
                Project.objects.filter(pk=project.pk).update(drupal_id=drupal_id)
            else:
                logger.warning(
                    f"No ID pair found for project with Iprox ID: {project.foreign_id}"
                )

    def read_id_mapping_file(self) -> dict[str, str]:
        iprox_drupal_mapping = {}
        with open(CSV_FILE_PATH, newline="", encoding="utf-8-sig") as csvfile:
            reader = csv.DictReader(csvfile, delimiter=";")
            if reader.fieldnames is None:
                raise CommandError(f"The CSV file is empty: {CSV_FILE_PATH}")
            if "iprox_id" not in reader.fieldnames or "dvo id" not in reader.fieldnames:
                raise CommandError(
                    "The CSV file must contain 'iprox_id' and 'dvo id' columns"
                )
            for row in reader:
                iprox_drupal_mapping[row["iprox_id"]] = row["dvo id"]

        return iprox_drupal_mapping
