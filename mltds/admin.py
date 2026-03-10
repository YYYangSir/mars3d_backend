from django.contrib import admin

from .models import User, Task, ImageInfo, ObjectInfo, SampleInfo, GlobalObjectInfo, HistoryActivityInfo
# Register your models here.

admin.site.register(User)
admin.site.register(Task)
admin.site.register(ObjectInfo)
admin.site.register(ImageInfo)
admin.site.register(SampleInfo)
admin.site.register(GlobalObjectInfo)
admin.site.register(HistoryActivityInfo)