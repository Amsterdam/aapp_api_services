"""Modules models for MBS"""

import re

from django.contrib.auth.models import User
from django.contrib.postgres.fields import ArrayField
from django.db import models, transaction
from django.db.models import ForeignKey
from django.forms import ValidationError
from django.utils import timezone

from core.validators import AappDeeplinkValidator
from modules.icons import ModuleIconPath


class MaintenanceUpdateError(ValidationError):
    pass


class Module(models.Model):
    """Slug definitions with Status (Enum)"""

    class Status(models.IntegerChoices):
        """Enum for various statuses"""

        INACTIVE = 0, "inactive"
        ACTIVE = 1, "active"

    slug = models.CharField(max_length=100, unique=True)
    status = models.IntegerField(choices=Status.choices, default=Status.ACTIVE)
    note = models.CharField(
        "Notitie",
        max_length=500,
        blank=True,
        null=True,
        help_text="Rede voor status wijziging. Alleen intern zichtbaar.",
    )
    app_reason = models.CharField(
        "App reden",
        max_length=500,
        blank=True,
        null=True,
        help_text="Rede voor status wijziging. Zichtbaar in de app.",
    )
    fallback_url = models.URLField(
        max_length=500,
        blank=True,
        null=True,
        help_text="URL om als backup te gebruiken.",
    )
    button_label = models.CharField(
        "Knop label",
        max_length=150,
        default="Bekijk op Amsterdam.nl",
        help_text="Label voor de knop die naar de fallback URL verwijst.",
    )
    is_new = models.BooleanField(
        "Is een nieuwe module",
        default=False,
        help_text="Geeft aan of deze module in het overzicht (in de app) een 'nieuw' label krijgt.",
    )
    is_mams_theme = models.BooleanField(
        "Mijn Amsterdam thema",
        default=False,
        help_text="Geeft aan of dit een thema van Mijn Amsterdam is.",
    )
    deeplink = models.CharField(
        max_length=500,
        blank=True,
        null=True,
        validators=[AappDeeplinkValidator()],
        help_text="Deeplink URL voor de module",
    )

    def __str__(self):
        return f"{self.slug} ({self.get_status_display()})"

    def clean(self):
        super().clean()

        if self.status == Module.Status.INACTIVE and not self.app_reason:
            raise ValidationError(
                "Een inactieve module moet een 'app reden' gedefinieerd hebben."
            )

        if self.status == Module.Status.ACTIVE:
            self.fallback_url = None
            self.app_reason = None
            self.note = None


class Maintenance(models.Model):
    NOTIFICATION_FIELDS = (
        "notification_center_at",
        "notification_title",
        "notification_body",
    )

    class Meta:
        verbose_name = "Onderhoud"
        verbose_name_plural = "Onderhoud"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(notification_center_at__isnull=True)
                | (~models.Q(notification_body="") & ~models.Q(notification_title="")),
                name="maintenance_notification_requires_content",
                violation_error_message="Vul een titel en bericht in bij een aankondigingsdatum.",
            ),
            models.CheckConstraint(
                condition=models.Q(module_alert_at__isnull=True)
                | (~models.Q(module_alert_body="") & ~models.Q(module_alert_title="")),
                name="maintenance_alert_requires_content",
                violation_error_message="Vul een titel en bericht in bij een modulemeldingsdatum.",
            ),
        ]

    module = models.ForeignKey(Module, on_delete=models.PROTECT)
    notification_center_at = models.DateTimeField(
        "Aankondiging in berichtencentrum op", blank=True, null=True
    )
    notification_title = models.CharField(
        "Titel berichtencentrum",
        max_length=200,
        blank=True,
        default="Gepland onderhoud",
    )
    notification_body = models.TextField(
        "Bericht in berichtencentrum", max_length=1000, blank=True
    )
    module_alert_at = models.DateTimeField("Modulemelding op", blank=True, null=True)
    module_alert_body = models.TextField("Tekst modulemelding", blank=True)
    module_alert_title = models.CharField(
        "Titel modulemelding", max_length=200, blank=True
    )
    module_alert_type = models.CharField(
        "Type modulemelding",
        choices=[("info", "info"), ("warning", "warning"), ("error", "error")],
        max_length=10,
        blank=True,
    )
    module_alert_url = models.URLField("URL modulemelding", max_length=500, blank=True)
    module_alert_url_label = models.CharField(
        "Label URL modulemelding", max_length=150, blank=True
    )
    module_offline_at = models.DateTimeField("Module offline op", blank=True, null=True)
    fallback_url = models.URLField(
        max_length=500,
        blank=True,
        null=True,
        help_text="URL om als backup te gebruiken.",
    )
    app_reason = models.CharField(
        "App reden",
        max_length=500,
        blank=True,
        null=True,
        help_text="Onderhouds bericht, zichtbaar op onderhoudspagina",
    )
    button_label = models.CharField(
        "Knop label",
        max_length=150,
        default="Bekijk op Amsterdam.nl",
        help_text="Label voor de knop die naar de fallback URL verwijst.",
    )
    is_deleted = models.BooleanField(
        "Verwijderd",
        default=False,
        help_text="Geeft aan of dit onderhoudsrecord is verwijderd en/of onderhoud niet meer actief is.",
    )

    @property
    def notification_is_locked(self):
        return bool(
            self.notification_center_at
            and self.notification_center_at
            <= timezone.now() + timezone.timedelta(minutes=1)
        )

    def notification_changed(self, previous):
        return previous is None or any(
            getattr(self, field) != getattr(previous, field)
            for field in self.NOTIFICATION_FIELDS
        )

    def validate_update(self, previous=None):
        if previous and self.module_id != previous.module_id:
            raise MaintenanceUpdateError(
                "De module kan na het aanmaken niet worden gewijzigd."
            )
        if (
            previous
            and previous.notification_is_locked
            and self.notification_changed(previous)
        ):
            raise MaintenanceUpdateError(
                "De notificatie kan vanaf een minuut voor verzending niet worden gewijzigd."
            )
        if self.notification_is_locked and (
            previous is None
            or self.notification_center_at != previous.notification_center_at
        ):
            raise MaintenanceUpdateError(
                {
                    "notification_center_at": "Kies een notificatiedatum die meer dan een minuut in de toekomst ligt."
                }
            )

    def clean(self):
        super().clean()
        previous = None if self._state.adding else type(self).objects.get(pk=self.pk)
        self.validate_update(previous)


class ModuleVersion(models.Model):
    """Module version definition"""

    module = models.ForeignKey(Module, on_delete=models.PROTECT)
    version = models.CharField("Versie", max_length=100)
    title = models.CharField("Titel", max_length=500)
    icon = models.CharField(
        "Icoon", max_length=100, choices=((i, i) for i in ModuleIconPath.keys())
    )
    description = models.TextField("Omschrijving", max_length=1000)
    created = models.DateTimeField("Aangemaakt", auto_now_add=True)
    modified = models.DateTimeField("Laatste wijziging", auto_now=True)

    class Meta:
        """Constraints"""

        constraints = [
            models.UniqueConstraint(
                fields=["module", "version"], name="unique_module_version"
            )
        ]

    def clean(self):
        # check is version is semantic versioning like "1.0.0"
        if not re.match(r"^\d+\.\d+\.\d+$", self.version):
            raise ValidationError(
                f"Versie '{self.version}' is geen semantic versioning format."
            )

    def __str__(self):
        return f"{self.title} ({self.version})"


class AppRelease(models.Model):
    version = models.CharField("Versie", max_length=100, unique=True)
    release_notes = models.CharField(max_length=2000, blank=True)
    published = models.DateTimeField(
        "Gepubliceerd",
        null=True,
        blank=True,
        help_text="De publicatiedatum bepaalt vanaf wanneer de release niet meer als pre-release te zien is en de release in aanmerking komt voor voor gebruik als latest version in update meldingen.",
    )
    unpublished = models.DateTimeField(
        "Ongepubliceerd",
        null=True,
        blank=True,
        help_text="De ongepubliceerd datum bepaalt vanaf wanneer gebruikers van deze release een geforceerde update melding krijgen en de app voor deze gebruikers onbruikbaar is.",
    )
    deprecated = models.DateTimeField(
        "Deprecated",
        null=True,
        blank=True,
        help_text="De deprecateddatum bepaalt vanaf wanneer gebruikers van deze release een update suggestie melding krijgen.",
    )
    created = models.DateTimeField("Aangemaakt", auto_now_add=True)
    modified = models.DateTimeField("Laatste bewerking", auto_now=True)
    modules = models.ManyToManyField(
        ModuleVersion,
        through="ReleaseModuleStatus",
        through_fields=("app_release", "module_version"),
        verbose_name="Modules in deze release",
    )
    module_order = ArrayField(
        models.CharField(max_length=500, blank=False),
        blank=True,
        null=True,
    )

    def __str__(self):
        return f"Release {self.version} ({self.created.date()})"


class Announcement(models.Model):
    class Meta:
        verbose_name = "Aankondiging"
        verbose_name_plural = "Aankondigingen"
        ordering = ["sort_order", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    announcement_deactive_at__gte=models.F("announcement_active_at")
                ),
                name="announcement_valid_dates",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(deeplink__isnull=True)
                    | models.Q(deeplink="")
                    | models.Q(link_label__isnull=False, link_label__gt="")
                ),
                name="announcement_deeplink_requires_label",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(deeplink__isnull=True)
                    | models.Q(deeplink="")
                    | ~models.Q(deeplink="amsterdam://new-feature")
                    | models.Q(html__isnull=False, html__gt="")
                ),
                name="announcement_new_feature_requires_html",
            ),
        ]

    release = models.ForeignKey(
        AppRelease,
        on_delete=models.PROTECT,
        related_name="announcements",
        verbose_name="Releaseversie",
        blank=True,
        null=True,
    )
    title = models.CharField("Titel", max_length=255)
    icon = models.CharField(
        "Icoon",
        max_length=100,
        choices=[(icon, icon) for icon in ModuleIconPath],
        blank=True,
        null=True,
    )
    deeplink = models.CharField(
        "Deeplink",
        max_length=500,
        validators=[AappDeeplinkValidator()],
        help_text="Vul een deeplink in. Gebruik 'amsterdam://new-feature' als 'Ontdek wat er nieuw is' pagina wordt gebruikt.",
    )
    link_label = models.CharField("Linklabel", max_length=150, blank=True, null=True)
    html = models.TextField("HTML", blank=True, null=True)
    announcement_active_at = models.DateTimeField("Actief vanaf")
    announcement_deactive_at = models.DateTimeField("Inactief vanaf")
    sort_order = models.IntegerField(
        "Sorteervolgorde",
        default=0,
        help_text="Een lager getal staat hoger in de lijst.",
    )

    def clean(self):
        super().clean()
        errors = {}
        if not (self.title or "").strip():
            errors["title"] = "Vul een titel in."
        if not (self.deeplink or "").strip():
            errors["deeplink"] = "Vul een deeplink in."
        if (
            self.announcement_active_at
            and self.announcement_deactive_at
            and self.announcement_deactive_at < self.announcement_active_at
        ):
            errors["announcement_deactive_at"] = (
                "De inactieve datum mag niet vóór de actieve datum liggen."
            )
        if self.deeplink and not (self.link_label or "").strip():
            errors["link_label"] = "Vul een linklabel in bij een deeplink."
        if self.deeplink == "amsterdam://new-feature" and not (self.html or "").strip():
            errors["html"] = "Vul HTML in bij de deeplink amsterdam://new-feature."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return self.title


class ReleaseModuleStatus(models.Model):
    class Meta:
        """Constraints"""

        constraints = [
            models.UniqueConstraint(
                fields=["app_release", "module_version"],
                name="unique_app_release_module_version",
            )
        ]
        verbose_name = "Release Module State"
        verbose_name_plural = "Release Module Status"
        ordering = ["sort_order"]

    class Status(models.IntegerChoices):
        """Enum for various statuses"""

        INACTIVE = 0, "inactive"
        ACTIVE = 1, "active"

    app_release = models.ForeignKey(AppRelease, on_delete=models.PROTECT)
    module_version = models.ForeignKey(
        ModuleVersion, on_delete=models.PROTECT, verbose_name="Module versie"
    )
    status = models.IntegerField(choices=Status.choices, default=Status.ACTIVE)
    sort_order = models.PositiveIntegerField(db_index=True)
    note = models.CharField(
        "Notitie",
        max_length=500,
        blank=True,
        null=True,
    )
    app_reason = models.CharField(
        "App reden",
        max_length=500,
        blank=True,
        null=True,
    )
    fallback_url = models.URLField(
        max_length=500,
        blank=True,
        null=True,
    )
    button_label = models.CharField(
        "Knop label",
        max_length=150,
        default="Bekijk op Amsterdam.nl",
        help_text="Label voor de knop die naar de fallback URL verwijst.",
    )

    def __str__(self):
        return ""

    def clean(self):
        super().clean()

        dup_exists = (
            ReleaseModuleStatus.objects.filter(
                app_release_id=self.app_release_id,
                module_version__module_id=self.module_version.module_id,
            )
            .exclude(pk=self.pk)
            .exists()
        )

        if dup_exists:
            raise ValidationError("Deze module bestaat al in de release.")

        if self.status == ReleaseModuleStatus.Status.INACTIVE and not self.app_reason:
            raise ValidationError(
                "In inactieve module moet een 'app reden' gedefinieerd hebben."
            )

        if self.status == ReleaseModuleStatus.Status.ACTIVE:
            self.fallback_url = None
            self.app_reason = None
            self.note = None

    def save(self, *args, **kwargs):
        with transaction.atomic():
            self.full_clean()
            super().save(*args, **kwargs)


class Notification(models.Model):
    class Meta:
        verbose_name = "Notificatie"
        verbose_name_plural = "Notificaties"
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(url__isnull=True) | models.Q(deeplink__isnull=True)
                ),
                name="url_and_deeplink_mutually_exclusive",
            )
        ]

    title = models.CharField("Titel", max_length=255)
    message = models.TextField("Bericht")
    url = models.URLField(null=True, blank=True)
    deeplink = models.CharField(
        null=True, blank=True, validators=[AappDeeplinkValidator()]
    )
    created_by = ForeignKey(
        User,
        verbose_name="Aangemaakt door",
        on_delete=models.PROTECT,
        related_name="notifications",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    send_at = models.DateTimeField("Versturen op", null=True, blank=True)
    nr_sessions = models.PositiveIntegerField("Bereik", default=0, editable=False)
    is_test = models.BooleanField("Test notificatie", default=True)

    def __str__(self) -> str:
        return f"Notificatie: {self.title[:50]}"


class TestDevice(models.Model):
    class Meta:
        verbose_name = "Test toestel"
        verbose_name_plural = "Test toestellen"

    device_id = models.CharField("Device ID", max_length=255, unique=True)
    name = models.CharField("Naam", max_length=255, blank=True, null=True)
