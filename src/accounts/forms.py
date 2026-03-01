from django import forms
from django.contrib.auth import authenticate

from accounts.models import User


class TeacherSignUpForm(forms.ModelForm):
    password1 = forms.CharField(widget=forms.PasswordInput, min_length=8)
    password2 = forms.CharField(widget=forms.PasswordInput, min_length=8)

    class Meta:
        model = User
        fields = ("email", "first_name", "last_name")

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("password1") != cleaned_data.get("password2"):
            raise forms.ValidationError("Passwords do not match.")
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.TEACHER
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


class TeacherLoginForm(forms.Form):
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop("request", None)
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        email = cleaned_data.get("email")
        password = cleaned_data.get("password")
        user = authenticate(self.request, email=email, password=password)
        if user is None or not user.is_teacher:
            raise forms.ValidationError("Invalid teacher credentials.")
        cleaned_data["user"] = user
        return cleaned_data


class StudentMagicRequestForm(forms.Form):
    email = forms.EmailField()
