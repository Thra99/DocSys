from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Folder, Document, UserProfile

class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = ['level', 'department', 'assistants']

class UserSerializer(serializers.ModelSerializer):
    profile = UserProfileSerializer(read_only=True)
    # 【新增】巧妙利用 Django 自带的 first_name 字段存昵称，免去修改数据库和迁移的麻烦！
    nickname = serializers.CharField(source='first_name', required=False, allow_blank=True)
    
    class Meta:
        model = User
        # 【修改】在 fields 里加上 'nickname'
        fields = ['id', 'username', 'email', 'nickname', 'profile']

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    class Meta:
        model = User
        fields = ['username', 'password', 'email']

    def create(self, validated_data):
        user = User.objects.create_user(**validated_data)
        #UserProfile.objects.create(user=user, level=1)
        return user

class FolderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Folder
        fields = '__all__'
        read_only_fields = ['creator', 'created_at']

class DocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Document
        fields = '__all__'
        read_only_fields = ['creator', 'updated_at']


# ================= 新增序列化器 =================
from .models import Comment, Favorite, ViewHistory, ShareLink

class CommentSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    
    class Meta:
        model = Comment
        fields = ['id', 'username', 'content', 'created_at']

# 用于在历史和收藏列表中展示简单的文档信息
class SimpleDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Document
        fields = ['id', 'title', 'visibility_level', 'updated_at']

class FavoriteSerializer(serializers.ModelSerializer):
    document_info = SimpleDocumentSerializer(source='document', read_only=True)
    class Meta:
        model = Favorite
        fields = ['id', 'document_info', 'created_at', 'document']

class ViewHistorySerializer(serializers.ModelSerializer):
    document_info = SimpleDocumentSerializer(source='document', read_only=True)
    class Meta:
        model = ViewHistory
        fields = ['id', 'document_info', 'viewed_at', 'document']