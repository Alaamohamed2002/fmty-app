"""Create a fictional لخصلي account with one conversation and one saved summary.

Everything here is made up for testing the screens and the API. The text is a
fictional lesson about photosynthesis; no real person, file or school is involved.

    python manage.py seed_lakhli_demo                 # demo@fmty.local
    python manage.py seed_lakhli_demo --email me@x.y  # another address
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from lakhli import processing
from lakhli.models import Conversation, Length, Message, SavedSummary

DEMO_LESSON = """
البناء الضوئي هو العملية اللي بتعمل بيها النبتة غذاءها بنفسها. العملية بتحصل في
البلاستيدات الخضراء اللي موجودة في خلايا الورقة، وجوا البلاستيدة فيه صبغة الكلوروفيل
اللي بتدي الورقة لونها الأخضر. الكلوروفيل بيمتص ضوء الشمس ويستخدم طاقته في تحويل
الماء وثاني أكسيد الكربون لحاجة اسمها الجلوكوز. النبتة بتاخد الماء من التربة عن طريق
الجذور، والماء بيطلع للساق في أنابيب صغيرة اسمها الخشب. ثاني أكسيد الكربون بيدخل
الورقة من فتحات صغيرة على السطح اسمها الثغور. العملية بتحتاج ضوء، ومية، وثاني أكسيد
كربون، وكلوروفيل. ناتج العملية جلوكوز بتتغذى بيه النبتة، وأكسجين بيطلع في الهوا.
الجلوكوز بيتخزن في النبتة على شكل نشا، وده اللي بناكل منه في البطاطس والأرز. لو الضوء
قل، البناء الضوئي بيقل، والنبتة بتضعف وبتطول ساقها عشان توصل للضوء. بالليل النبتة
بتتنفس زي الكائنات الحية، بتاخد أكسجين وبتطلع ثاني أكسيد كربون، لكن التنفس ده أقل بكتير
من البناء الضوئي اللي بيحصل في النهار.
""".strip()


class Command(BaseCommand):
    help = "ينشئ حساب تجريبي بمحادثة وملخص محفوظ، ببيانات وهمية."

    def add_arguments(self, parser):
        parser.add_argument("--email", default="demo@fmty.local")
        parser.add_argument("--password", default=None, help="لو مش موجود، الحساب مش هيعرف يدخل بكلمة سر.")

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        email = options["email"].strip().lower()

        user, created = User.objects.get_or_create(
            email=email,
            defaults={"name": "حساب تجريبي", "role": User.Role.STUDENT},
        )
        if created:
            if options["password"]:
                user.set_password(options["password"])
            else:
                user.set_unusable_password()
            user.save()

        conversation, made = Conversation.objects.get_or_create(
            owner=user,
            title="درس البناء الضوئي (مثال)",
            defaults={"source_kind": Conversation.SourceKind.TEXT},
        )
        if not made:
            self.stdout.write(f"المحادثة موجودة بالفعل: #{conversation.pk}")
        else:
            Message.objects.create(
                conversation=conversation, role=Message.Role.USER, text=DEMO_LESSON
            )
            summary = processing.summarize(DEMO_LESSON, Length.MEDIUM)
            reply = Message.objects.create(
                conversation=conversation,
                role=Message.Role.ASSISTANT,
                text=summary.text,
                length=summary.length,
                engine=summary.engine,
            )
            SavedSummary.objects.create(
                owner=user,
                conversation=conversation,
                source_message=reply,
                title=conversation.title,
                text=reply.text,
                length=reply.length,
                engine=reply.engine,
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"تم. الحساب {email} — محادثة #{conversation.pk}، "
                f"وملخصات محفوظة: {user.lakhli_summaries.count()}"
            )
        )
