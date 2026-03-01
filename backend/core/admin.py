# backend/core/admin.py
from django.contrib import admin
from .models import Folder, Document, UserProfile

# 让 UserProfile 出现在管理后台
@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'level') # 在列表页显示用户名和等级
    list_editable = ('level',)       # 允许在列表页直接修改等级
    search_fields = ('user__username',)

admin.site.register(Folder)
admin.site.register(Document)