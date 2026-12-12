"""Every read of exam data goes through here, always scoped to one user.

A missing row and a row that belongs to someone else look the same to the caller:
both come back as None and the view answers 404, so the API cannot be used to find
out whether another account has an exam.
"""
from lakhli.models import SavedSummary

from .models import Exam, Question


def exams_for(user):
    return Exam.objects.filter(owner=user)


def exam_for(user, pk):
    return exams_for(user).filter(pk=pk).first()


def question_for(exam, question_id):
    return exam.questions.filter(pk=question_id).first()


def summaries_for(user):
    return SavedSummary.objects.filter(owner=user)


__all__ = ["exams_for", "exam_for", "question_for", "summaries_for", "Exam", "Question"]
