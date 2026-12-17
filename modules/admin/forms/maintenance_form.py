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

        candidate = copy(self.instance)
        for name in ("module", *Maintenance.NOTIFICATION_FIELDS):
            if name in self.fields:
                continue

            # Django excludes readonly fields, but a stale form can still submit them.
            field = MaintenanceForm.base_fields[name]
            bound_field = field.get_bound_field(self, name)
            if not field.widget.value_omitted_from_data(
                self.data, self.files, bound_field.html_name
            ):
                setattr(candidate, name, field.clean(bound_field.data))

        candidate.validate_update(self.instance)
        return cleaned_data
