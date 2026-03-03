import uuid
from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
from datetime import timedelta

LEVEL_CHOICES = (
    (1, 'L1: 公开'), (2, 'L2: 部门内部'), (3, 'L3: 项目组/跨部门'),
    (4, 'L4: 核心机密'), (5, 'L5: 私有')
)

class Department(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="部门名称")

class ProjectGroup(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="项目组名称")
    members = models.ManyToManyField(User, related_name='project_groups', blank=True)

class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    level = models.IntegerField(choices=LEVEL_CHOICES, default=1, verbose_name="权限等级")
    #   新增：系统唯一最高管理员标识
    is_system_admin = models.BooleanField(default=False, verbose_name="系统管理员")
    
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True)
    assistants = models.ManyToManyField(User, related_name='assisted_bosses', blank=True)

class Folder(models.Model):
    name = models.CharField(max_length=100)
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='subfolders')
    creator = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_folders')
    visibility_level = models.IntegerField(choices=LEVEL_CHOICES, default=5)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True)
    project_group = models.ForeignKey(ProjectGroup, on_delete=models.SET_NULL, null=True, blank=True)
    allowed_users = models.ManyToManyField(User, related_name='accessible_folders', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class Tag(models.Model):
    name = models.CharField(max_length=50, unique=True, verbose_name="标签名称")
    
    def __str__(self):
        return self.name

class Document(models.Model):
    title = models.CharField(max_length=200)
    content = models.TextField(null=True, blank=True)
    folder = models.ForeignKey(Folder, on_delete=models.CASCADE, null=True, blank=True, related_name='documents')
    creator = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_documents')
    visibility_level = models.IntegerField(choices=LEVEL_CHOICES, default=5)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True)
    project_group = models.ForeignKey(ProjectGroup, on_delete=models.SET_NULL, null=True, blank=True)
    allowed_users = models.ManyToManyField(User, related_name='accessible_documents', blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    tags = models.ManyToManyField(Tag, related_name='documents', blank=True, verbose_name="文档标签")
    view_count = models.PositiveIntegerField(default=0, verbose_name="阅读量")


@receiver(post_save, sender=User)
def auto_assign_user_level(sender, instance, created, **kwargs):
    if created:
        user_count = User.objects.count()
        if user_count == 1:
            #   第一个用户不仅是 L5，而且是唯一的系统管理员
            UserProfile.objects.get_or_create(user=instance, defaults={'level': 5, 'is_system_admin': True})
            print(f"检测到首位用户 {instance.username}，已自动分配 L5 及系统管理员身份")
        else:
            UserProfile.objects.get_or_create(user=instance, defaults={'level': 1, 'is_system_admin': False})
            print(f"新用户 {instance.username} 注册，默认 L1 访客权限")

class EmailVerificationCode(models.Model):
    email = models.EmailField(max_length=254, verbose_name="邮箱")
    code = models.CharField(max_length=6, verbose_name="验证码")
    created_at = models.DateTimeField(auto_now_add=True)
    def is_valid(self):
        return timezone.now() - self.created_at < timedelta(minutes=5)
    
class SystemSetting(models.Model):
    system_name = models.CharField(max_length=100, default=" DocSys 知识库")
    def __str__(self): return self.system_name
    
class DocumentVersion(models.Model):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='versions')
    title = models.CharField(max_length=200)
    content = models.TextField(null=True, blank=True)
    editor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-created_at']


# ================= 新增：评论、收藏、历史、分享模块 =================

class Comment(models.Model):
    """文档评论表"""
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='comments')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    content = models.TextField(verbose_name="评论内容")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at'] # 最新的评论在前面

class Favorite(models.Model):
    """文档收藏表"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='favorites')
    document = models.ForeignKey(Document, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'document') # 联合唯一，防止重复收藏

class ViewHistory(models.Model):
    """最近浏览历史表"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='view_histories')
    document = models.ForeignKey(Document, on_delete=models.CASCADE)
    viewed_at = models.DateTimeField(auto_now=True) # 每次保存/更新时自动记录当前时间

    class Meta:
        unique_together = ('user', 'document')
        ordering = ['-viewed_at'] # 最近看的在最前面

class ShareLink(models.Model):
    """文档分享链接表"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    # 可以通过这个 uuid 在外部免登录访问文档的只读版本