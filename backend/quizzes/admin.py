from django.contrib import admin

from .models import (
    Quiz,
    QuizAnswer,
    QuizAnswerCorrection,
    QuizAttempt,
    QuizQuestion,
    QuizQuestionRubric,
    TeacherGradingCalibration,
)

admin.site.register(Quiz)
admin.site.register(QuizQuestion)
admin.site.register(QuizQuestionRubric)
admin.site.register(QuizAttempt)
admin.site.register(QuizAnswer)
admin.site.register(QuizAnswerCorrection)
admin.site.register(TeacherGradingCalibration)
