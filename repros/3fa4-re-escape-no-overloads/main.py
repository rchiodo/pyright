# Reduced from django/core/management/commands/makemessages.py:139 (BuildFile.postprocess_messages).
# In the Django benchmark, Django's untyped cached_property makes old_path infer as "cached_property",
# so an argument error already existed at re.escape(old_path). The new typeshed re.escape overloads
# (typeshed 3fa4803aa) add a "No overloads" summary diagnostic at the same call.
import re


class cached_property:  # shape of django.utils.functional.cached_property (untyped)
    def __init__(self, func, name=None):
        self.real_func = func

    def __get__(self, instance, cls=None):
        if instance is None:
            return self
        res = instance.__dict__[self.name] = self.func(instance)
        return res


class BuildFile:
    def __init__(self, translatable):
        self.translatable = translatable

    @cached_property
    def work_path(self):
        return self.translatable.path

    def postprocess_messages(self, msgs: str) -> str:
        old_path = self.work_path
        return re.sub(r"^(#: .*)(" + re.escape(old_path) + r")", "", msgs)
