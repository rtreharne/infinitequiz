from django import forms

from classroom.models import Classroom


class ClassroomForm(forms.ModelForm):
    allowed_domains_raw = forms.CharField(
        required=True,
        help_text="Comma-separated domains (example: liverpool.ac.uk, school.org).",
    )

    class Meta:
        model = Classroom
        fields = (
            "name",
            "description",
            "repeat_enabled",
            "repeat_window",
            "exam_threshold_accuracy",
            "exam_threshold_coverage",
            "exam_question_count",
            "exam_pass_threshold",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["allowed_domains_raw"].initial = ", ".join(self.instance.allowed_domains_normalized)

    def clean_allowed_domains_raw(self):
        value = self.cleaned_data["allowed_domains_raw"]
        domains = [item.strip().lower() for item in value.split(",") if item.strip()]
        if not domains:
            raise forms.ValidationError("Provide at least one allowed domain.")
        return domains

    def save(self, commit=True):
        instance: Classroom = super().save(commit=False)
        instance.allowed_domains = self.cleaned_data["allowed_domains_raw"]
        if commit:
            instance.save()
        return instance
