from django.contrib import admin
from .models import (
    Course,
    CourseResource,
    ResourceProcessingJob,
    Classroom,
    ClassroomEnrollment,
    Subject,
    SubjectEnrollment,
    Syllabus,
)

admin.site.register(Subject)
admin.site.register(SubjectEnrollment)
admin.site.register(Course)
admin.site.register(Classroom)
admin.site.register(ClassroomEnrollment)
admin.site.register(CourseResource)
admin.site.register(ResourceProcessingJob)
admin.site.register(Syllabus)

