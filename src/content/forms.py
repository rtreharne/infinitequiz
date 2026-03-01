from django import forms

from content.models import Document


class DocumentUploadForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ("file",)

    def clean_file(self):
        file = self.cleaned_data["file"]
        suffix = file.name.split(".")[-1].lower()
        if suffix not in {"txt", "docx", "pptx", "pdf"}:
            raise forms.ValidationError("Only .txt, .docx, .pptx, .pdf files are supported.")
        return file
