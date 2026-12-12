"""The English side of the form errors.

Django builds the errors on the server in Arabic, which is right for the Arabic page. The
English view needs the same error in English, so each message has a counterpart here and
the templates print both, showing the one that matches the chosen language.
"""
from django import template

register = template.Library()

EN = {
    "اكتب إيميلك.": "Type your email.",
    "الإيميل ده مش مظبوط، راجع الكتابة.": "That email does not look right; check what you typed.",
    "الإيميل ده مستخدم قبل كده، جرّب تدخل بدل ما تعمل حساب.":
        "That email is already used. Sign in instead of creating another account.",
    "اكتب الباسورد.": "Type your password.",
    "الباسورد لازم يبقى ٨ حروف على الأقل.": "The password needs to be 8 characters at least.",
    "الباسورد ده سهل تتوقعه. جرّب واحد أطول وفيه حروف وأرقام.":
        "That password is easy to guess. Try a longer one with letters and numbers.",
    "اكتب اسمك.": "Type your name.",
    "اكتب اسمك، حرفين على الأقل.": "Type your name, two letters at least.",
    "الاسم أطول من اللازم.": "That name is longer than we can take.",
    "اختار طالب ولا مدرس.": "Pick student or teacher.",
    "الإيميل أو الباسورد مش مظبوط. جرّب تاني.":
        "The email or the password is not right. Try again.",
    "الباسورد الحالي مش مظبوط.": "That current password is not right.",
    "الباسورد الجديد لازم يبقى ٨ حروف على الأقل.": "The new password needs to be 8 characters at least.",
    "الباسورد الجديد ده سهل تتوقعه. جرّب واحد أطول وفيه حروف وأرقام.":
        "That new password is easy to guess. Try a longer one with letters and numbers.",
    "الباسورد الجديد لازم يبقى مختلف عن القديم.": "The new password has to be different from the old one.",
    "الباسورد الجديد وتأكيده مش زي بعض.": "The new password and its confirmation do not match.",
    "محاولات كتير في وقت قصير. استنى شوية وجرّب تاني.":
        "Too many attempts in a short time. Wait a little and try again.",
}


@register.filter
def en_error(message):
    """The English wording of a server error, or the message itself when we have none."""
    text = str(message or "").strip()
    return EN.get(text, text)
