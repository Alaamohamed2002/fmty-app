"""Server-side validation for the two auth forms.

The messages match the wording the pages already use in their inline hints, so a
server error and a browser error look like the same product.
"""
from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

User = get_user_model()

MSG_EMAIL_REQUIRED = "اكتب إيميلك."
MSG_EMAIL_INVALID = "الإيميل ده مش مظبوط، راجع الكتابة."
MSG_EMAIL_TAKEN = "الإيميل ده مستخدم قبل كده، جرّب تدخل بدل ما تعمل حساب."
MSG_PASSWORD_REQUIRED = "اكتب الباسورد."
MSG_PASSWORD_SHORT = "الباسورد لازم يبقى ٨ حروف على الأقل."
MSG_PASSWORD_WEAK = "الباسورد ده سهل تتوقعه. جرّب واحد أطول وفيه حروف وأرقام."
MSG_NAME_REQUIRED = "اكتب اسمك."
MSG_NAME_SHORT = "اكتب اسمك، حرفين على الأقل."
MSG_LOGIN_FAILED = "الإيميل أو الباسورد مش مظبوط. جرّب تاني."
MSG_CURRENT_WRONG = "الباسورد الحالي مش مظبوط."
MSG_NEW_SHORT = "الباسورد الجديد لازم يبقى ٨ حروف على الأقل."
MSG_NEW_WEAK = "الباسورد الجديد ده سهل تتوقعه. جرّب واحد أطول وفيه حروف وأرقام."
MSG_NEW_SAME = "الباسورد الجديد لازم يبقى مختلف عن القديم."
MSG_CONFIRM_MISMATCH = "الباسورد الجديد وتأكيده مش زي بعض."


class RegisterForm(forms.Form):
    role = forms.ChoiceField(
        choices=User.Role.choices,
        initial=User.Role.STUDENT,
        error_messages={"invalid_choice": "اختار طالب ولا مدرس."},
    )
    name = forms.CharField(
        max_length=80,
        error_messages={"required": MSG_NAME_REQUIRED, "max_length": "الاسم أطول من اللازم."},
    )
    email = forms.EmailField(
        error_messages={"required": MSG_EMAIL_REQUIRED, "invalid": MSG_EMAIL_INVALID},
    )
    password = forms.CharField(
        error_messages={"required": MSG_PASSWORD_REQUIRED},
    )

    def clean_name(self):
        name = " ".join(self.cleaned_data["name"].split())
        if len(name) < 2:
            raise forms.ValidationError(MSG_NAME_SHORT, code="name_short")
        return name

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(MSG_EMAIL_TAKEN, code="email_taken")
        return email

    def clean_password(self):
        password = self.cleaned_data["password"]
        if len(password) < 8:
            raise forms.ValidationError(MSG_PASSWORD_SHORT, code="password_short")
        # the similarity check needs the name and email to compare against
        candidate = User(
            email=self.cleaned_data.get("email", ""), name=self.cleaned_data.get("name", "")
        )
        try:
            validate_password(password, user=candidate)
        except ValidationError:
            raise forms.ValidationError(MSG_PASSWORD_WEAK, code="password_weak")
        return password

    def save(self):
        return User.objects.create_user(
            email=self.cleaned_data["email"],
            password=self.cleaned_data["password"],
            name=self.cleaned_data["name"],
            role=self.cleaned_data["role"],
        )


class LoginForm(forms.Form):
    email = forms.EmailField(
        error_messages={"required": MSG_EMAIL_REQUIRED, "invalid": MSG_EMAIL_INVALID},
    )
    password = forms.CharField(
        error_messages={"required": MSG_PASSWORD_REQUIRED},
    )

    def __init__(self, *args, request=None, **kwargs):
        self.request = request
        self.user = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        email = cleaned.get("email")
        password = cleaned.get("password")
        if email and password:
            self.user = authenticate(self.request, username=email.strip().lower(), password=password)
            if self.user is None:
                # Same message for "no such account" and "wrong password" so the
                # form cannot be used to find out which emails exist.
                raise forms.ValidationError(MSG_LOGIN_FAILED, code="login_failed")
        return cleaned


class ChangePasswordForm(forms.Form):
    """Her own password change: the current one, then the new one twice."""

    current_password = forms.CharField(error_messages={"required": MSG_PASSWORD_REQUIRED})
    new_password = forms.CharField(error_messages={"required": MSG_PASSWORD_REQUIRED})
    confirm_password = forms.CharField(error_messages={"required": MSG_PASSWORD_REQUIRED})

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_current_password(self):
        current = self.cleaned_data["current_password"]
        if not self.user or not self.user.check_password(current):
            raise forms.ValidationError(MSG_CURRENT_WRONG, code="current_wrong")
        return current

    def clean(self):
        cleaned = super().clean()
        new = cleaned.get("new_password")
        confirm = cleaned.get("confirm_password")
        if new and confirm and new != confirm:
            self.add_error(
                "confirm_password",
                forms.ValidationError(MSG_CONFIRM_MISMATCH, code="confirm_mismatch"),
            )
        if new:
            if len(new) < 8:
                self.add_error("new_password", forms.ValidationError(MSG_NEW_SHORT, code="password_short"))
            elif self.user and self.user.check_password(new):
                self.add_error("new_password", forms.ValidationError(MSG_NEW_SAME, code="password_same"))
            else:
                try:
                    validate_password(new, user=self.user)
                except ValidationError:
                    self.add_error("new_password", forms.ValidationError(MSG_NEW_WEAK, code="password_weak"))
        return cleaned
