from rest_framework import status, generics, viewsets, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import PermissionDenied
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from rest_framework.authtoken.models import Token
from django.db.models import Q
from .models import UserProfile, Folder, Document, EmailVerificationCode, SystemSetting, DocumentVersion
from .serializers import UserSerializer, RegisterSerializer, FolderSerializer, DocumentSerializer
import random
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone
from .models import Comment, Favorite, ViewHistory, ShareLink
from .serializers import CommentSerializer, FavoriteSerializer, ViewHistorySerializer

# 🚀 核心防线：拦截 L1 访客的任何写操作
class IsL2OrHigherToModify(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS: # GET 请求直接放行
            return True
        user_level = request.user.profile.level if hasattr(request.user, 'profile') else 1
        if user_level == 1:
            raise PermissionDenied("L1 访客模式：您只能查看公开文档，无权进行创建、修改或删除操作。")
        return True

class IsCreatorOrAdminReadOnly(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        user_level = request.user.profile.level if hasattr(request.user, 'profile') else 1
        is_sys_admin = getattr(request.user.profile, 'is_system_admin', False) if hasattr(request.user, 'profile') else False
        return obj.creator == request.user or user_level == 5 or is_sys_admin

@api_view(['POST'])
@permission_classes([AllowAny])
def login_view(request):
    username = request.data.get('username')
    password = request.data.get('password')
    user = authenticate(username=username, password=password)
    if user:
        token, _ = Token.objects.get_or_create(user=user)
        profile = getattr(user, 'profile', None)
        level = profile.level if profile else 1
        is_sys_admin = profile.is_system_admin if profile else False
        return Response({
            'token': token.key, 'username': user.username, 
            'level': level, 'is_system_admin': is_sys_admin 
        })
    return Response({'error': '用户名或密码错误'}, status=400)

class CurrentUserView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        user = request.user
        profile = getattr(user, 'profile', None)
        return Response({
            'id': user.id,
            'username': user.username,
            'level': profile.level if profile else 1,
            'is_system_admin': profile.is_system_admin if profile else False,
            'email': user.email
        })

    def put(self, request):
        user = request.user
        email = request.data.get('email')
        old_password = request.data.get('old_password')
        new_password = request.data.get('new_password')
        if email and email != user.email:
            if User.objects.filter(email=email).exclude(id=user.id).exists():
                return Response({'error': '该邮箱已被其他账号绑定'}, status=400)
            user.email = email
        if old_password and new_password:
            if not user.check_password(old_password):
                return Response({'error': '原密码错误'}, status=400)
            user.set_password(new_password)
            Token.objects.filter(user=user).delete()
            Token.objects.create(user=user)
        user.save()
        return Response({'message': '个人资料更新成功'})

    def delete(self, request):
        user = request.user
        profile = getattr(user, 'profile', None)
        if profile and profile.is_system_admin:
            return Response({'error': '第一系统管理员无法直接注销账号，请先将身份转让给其他管理员！'}, status=403)
        user.delete()
        return Response({'message': '账号已彻底注销'})

class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

@api_view(['GET', 'PUT', 'DELETE'])
@permission_classes([IsAuthenticated])
def manage_users(request, pk=None):
    req_profile = getattr(request.user, 'profile', None)
    req_level = req_profile.level if req_profile else 1
    is_sys_admin = req_profile.is_system_admin if req_profile else False

    if req_level <= 2:
        return Response({'error': '越权访问！仅限 L3 及以上管理人员可用'}, status=403)

    if request.method == 'GET':
        users = User.objects.all().order_by('id')
        data = [{
            'id': u.id, 'username': u.username, 'email': u.email,
            'level': getattr(u.profile, 'level', 1),
            'is_system_admin': getattr(u.profile, 'is_system_admin', False)
        } for u in users]
        return Response(data)

    target_user = User.objects.get(pk=pk)
    target_profile = getattr(target_user, 'profile', None)
    target_level = target_profile.level if target_profile else 1
    target_is_sys_admin = target_profile.is_system_admin if target_profile else False

    if request.method == 'PUT':
        new_level = request.data.get('level')
        if not is_sys_admin:
            if target_level >= req_level:
                return Response({'error': '您无权修改同级或上级成员的权限'}, status=403)
            if new_level > req_level:
                return Response({'error': '您不能将成员提拔至高于自己的等级'}, status=403)
        
        target_profile.level = new_level
        target_profile.save()
        return Response({'message': '用户等级更新成功'})

    if request.method == 'DELETE':
        if target_user == request.user:
            return Response({'error': '不能在管理界面删除自己'}, status=400)
        if target_is_sys_admin:
            return Response({'error': '无法删除系统最高创始人！'}, status=403)
        if not is_sys_admin and target_level >= req_level:
            return Response({'error': '您无权删除同级或上级成员'}, status=403)
        
        target_user.delete()
        return Response({'message': '用户已永久删除'})

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def transfer_admin(request):
    req_profile = getattr(request.user, 'profile', None)
    if not req_profile or not req_profile.is_system_admin:
        return Response({'error': '仅现任第一系统管理员可执行此操作！'}, status=403)
    
    target_id = request.data.get('target_user_id')
    try:
        target_user = User.objects.get(pk=target_id)
        target_profile = target_user.profile
        
        target_profile.is_system_admin = True
        target_profile.level = 5
        target_profile.save()
        
        req_profile.is_system_admin = False
        req_profile.save()
        return Response({'message': '第一系统管理员身份已成功转让！'})
    except User.DoesNotExist:
        return Response({'error': '目标用户不存在'}, status=404)

class FolderViewSet(viewsets.ModelViewSet):
    serializer_class = FolderSerializer
    permission_classes = [permissions.IsAuthenticated, IsCreatorOrAdminReadOnly, IsL2OrHigherToModify]

    def get_queryset(self):
        user = self.request.user
        user_level = user.profile.level if hasattr(user, 'profile') else 1
        if getattr(user.profile, 'is_system_admin', False) or user_level == 5:
            qs = Folder.objects.all()
        else:
            qs = Folder.objects.filter(Q(visibility_level__lte=user_level) | Q(creator=user)).distinct()
        search_query = self.request.query_params.get('search', None)
        if search_query: qs = qs.filter(name__icontains=search_query)
        return qs

    def perform_create(self, serializer):
        serializer.save(creator=self.request.user)
        
    def perform_update(self, serializer):
        serializer.save()

class DocumentViewSet(viewsets.ModelViewSet):
    serializer_class = DocumentSerializer
    permission_classes = [permissions.IsAuthenticated, IsCreatorOrAdminReadOnly, IsL2OrHigherToModify]

    def get_queryset(self):
        user = self.request.user
        user_level = user.profile.level if hasattr(user, 'profile') else 1
        if getattr(user.profile, 'is_system_admin', False) or user_level == 5:
            qs = Document.objects.all()
        else:
            qs = Document.objects.filter(Q(visibility_level__lte=user_level) | Q(creator=user)).distinct()
        search_query = self.request.query_params.get('search', None)
        if search_query:
            qs = qs.filter(Q(title__icontains=search_query) | Q(content__icontains=search_query))
        return qs.order_by('-updated_at')

    def perform_create(self, serializer):
        serializer.save(creator=self.request.user)
        
    def perform_update(self, serializer):
        doc = serializer.save()
        DocumentVersion.objects.create(document=doc, title=doc.title, content=doc.content, editor=self.request.user)

@api_view(['POST'])
@permission_classes([AllowAny])
def send_reset_code(request):
    email = request.data.get('email')
    if not User.objects.filter(email=email).exists():
        return Response({'error': '该邮箱未绑定任何账号，请检查'}, status=400)
    code = str(random.randint(100000, 999999))
    EmailVerificationCode.objects.filter(email=email).delete()
    EmailVerificationCode.objects.create(email=email, code=code)
    try:
        send_mail('密码重置验证码', f'您的验证码是：{code}', settings.EMAIL_HOST_USER, [email], fail_silently=False)
        return Response({'message': '验证码已发送'})
    except:
        return Response({'error': '邮件服务器异常'}, status=500)

@api_view(['POST'])
@permission_classes([AllowAny])
def reset_password(request):
    email = request.data.get('email')
    code = request.data.get('code')
    new_password = request.data.get('new_password')
    record = EmailVerificationCode.objects.filter(email=email, code=code).last()
    if not record or not record.is_valid():
        return Response({'error': '验证码错误或过期'}, status=400)
    user = User.objects.get(email=email)
    user.set_password(new_password)
    user.save()
    record.delete()
    return Response({'message': '密码重置成功'})

@api_view(['GET', 'PUT'])
@permission_classes([AllowAny])
def system_setting_view(request):
    setting, _ = SystemSetting.objects.get_or_create(id=1)
    if request.method == 'GET':
        return Response({'system_name': setting.system_name})
    if request.method == 'PUT':
        user_level = request.user.profile.level if hasattr(request.user, 'profile') else 1
        if user_level != 5:
            return Response({'error': '越权访问！仅限 L5 管理员修改系统名称'}, status=403)
        setting.system_name = request.data.get('system_name', setting.system_name)
        setting.save()
        return Response({'system_name': setting.system_name, 'message': '修改成功'})

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_document_versions(request, doc_id):
    versions = DocumentVersion.objects.filter(document_id=doc_id)[:20]
    data = [{'id': v.id, 'title': v.title, 'editor_name': v.editor.username if v.editor else '未知', 'created_at': v.created_at} for v in versions]
    return Response(data)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_single_version(request, version_id):
    try:
        version = DocumentVersion.objects.get(id=version_id)
        return Response({'title': version.title, 'content': version.content})
    except DocumentVersion.DoesNotExist:
        return Response({'error': '版本不存在'}, status=404)
    
# ================= 新增：评论、收藏、浏览历史、分享 接口 =================

# 1. 评论功能 (获取评论 & 发表评论)
@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def document_comments(request, doc_id):
    try:
        doc = Document.objects.get(id=doc_id)
    except Document.DoesNotExist:
        return Response({'error': '文档不存在'}, status=404)
        
    if request.method == 'GET':
        comments = Comment.objects.filter(document=doc)
        serializer = CommentSerializer(comments, many=True)
        return Response(serializer.data)
        
    elif request.method == 'POST':
        # L1 访客也可以评论，如果想限制 L1 不能评论，这里可以加判断
        content = request.data.get('content')
        if not content:
            return Response({'error': '评论内容不能为空'}, status=400)
        Comment.objects.create(document=doc, user=request.user, content=content)
        return Response({'message': '评论成功'})

# 2. 收藏功能 (切换收藏状态 & 获取收藏列表)
@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def favorite_document(request, doc_id=None):
    if request.method == 'POST':
        if not doc_id: return Response({'error': '缺少文档ID'}, status=400)
        doc = Document.objects.get(id=doc_id)
        fav, created = Favorite.objects.get_or_create(user=request.user, document=doc)
        if not created:
            fav.delete() # 已经收藏了，再次点击就是取消收藏
            return Response({'is_favorited': False, 'message': '已取消收藏'})
        return Response({'is_favorited': True, 'message': '收藏成功'})
        
    elif request.method == 'GET':
        favs = Favorite.objects.filter(user=request.user).select_related('document')
        serializer = FavoriteSerializer(favs, many=True)
        return Response(serializer.data)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def check_favorite_status(request, doc_id):
    is_fav = Favorite.objects.filter(user=request.user, document_id=doc_id).exists()
    return Response({'is_favorited': is_fav})

# 3. 浏览历史功能 (记录浏览 & 获取最近一周记录)
@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def view_history(request, doc_id=None):
    if request.method == 'POST':
        # 记录浏览历史：打开文档时调用
        if not doc_id: return Response(status=400)
        doc = Document.objects.get(id=doc_id)
        ViewHistory.objects.update_or_create(
            user=request.user, document=doc,
            defaults={'viewed_at': timezone.now()}
        )
        return Response({'message': '记录成功'})
        
    elif request.method == 'GET':
        # 获取最近一周的历史，最多 20 条
        one_week_ago = timezone.now() - timezone.timedelta(days=7)
        histories = ViewHistory.objects.filter(
            user=request.user, viewed_at__gte=one_week_ago
        ).order_by('-viewed_at')[:20]
        serializer = ViewHistorySerializer(histories, many=True)
        return Response(serializer.data)

# 4. 分享链接功能
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def generate_share_link(request, doc_id):
    doc = Document.objects.get(id=doc_id)
    # 给这个文档生成一个唯一的分享链接，已经生成过的直接返回
    share, created = ShareLink.objects.get_or_create(document=doc, created_by=request.user)
    return Response({'share_uuid': share.id})

@api_view(['GET'])
@permission_classes([AllowAny]) # ⚠️ 允许任何人（包括未登录用户）通过 UUID 访问
def get_shared_document(request, share_uuid):
    try:
        share = ShareLink.objects.get(id=share_uuid)
        doc = share.document
        return Response({
            'title': doc.title,
            'content': doc.content,
            'shared_by': share.created_by.username,
            'shared_at': share.created_at
        })
    except ShareLink.DoesNotExist:
        return Response({'error': '分享链接无效或已过期'}, status=404)