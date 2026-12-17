from copy import copy

from django import forms

from modules.admin.widgets import MinuteDateTimeWidget
from modules.models import Maintenance


class MaintenanceForm(forms.ModelForm):
    class Meta:
        model = Maintenance
        fields = "__all__"
        field_classes = {"notification_center_at": forms.SplitDateTimeField}
        widgets = {"notification_center_at": MinuteDateTimeWidget}

    def clean(self):
        cleaned_data = super().clean()
        if self.instance._state.adding:
            return cleaned_data

        previous = Maintenance.objects.get(pk=self.instance.pk)
        candidate = copy(self.instance)
        for name in (
            "module",
            "notification_center_at",
            "notification_title",
            "notification_body",
        ):
            if name in self.fields:
                if name in cleaned_data:
                    setattr(candidate, name, cleaned_data[name])
                continue

            # Django excludes readonly fields, but a stale form can still submit them.
            field = MaintenanceForm.base_fields[name]
            prefixed_name = self.add_prefix(name)
            if not field.widget.value_omitted_from_data(
                self.data, self.files, prefixed_name
            ):
                value = field.widget.value_from_datadict(
                    self.data, self.files, prefixed_name
                )
                try:
                    setattr(candidate, name, field.clean(value))
                except forms.ValidationError as error:
                    raise forms.ValidationError(
                        f"{field.label}: {' '.join(error.messages)}"
                    ) from error

        candidate.validate_update(previous)
        return cleaned_data
