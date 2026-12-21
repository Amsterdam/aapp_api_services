from django import forms
from django.contrib.admin.widgets import AdminSplitDateTime


class MinuteDateTimeWidget(AdminSplitDateTime):
    def __init__(self, attrs=None):
        super().__init__(attrs)
        self.widgets[1] = forms.TimeInput(
            format="%H:%M", attrs={"type": "time", "step": 60}
        )
