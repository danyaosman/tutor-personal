import logging

from django.db.models.signals import post_delete
from django.dispatch import receiver

from analytics.models import TeachingStyleResource

from .models import CourseResource


logger = logging.getLogger(__name__)


def delete_stored_file(instance):
    stored_file = getattr(instance, "file", None)
    if not stored_file or not stored_file.name:
        return
    try:
        stored_file.delete(save=False)
    except Exception:
        logger.exception("Could not delete stored file %s.", stored_file.name)


@receiver(post_delete, sender=CourseResource)
def delete_course_resource_file(sender, instance, **kwargs):
    delete_stored_file(instance)


@receiver(post_delete, sender=TeachingStyleResource)
def delete_teaching_style_resource_file(sender, instance, **kwargs):
    delete_stored_file(instance)
