import random
import markdown
import pdfkit
from docx import Document as DocxDocument
from urllib.parse import quote

from django.conf import settings
from django.core.mail import send_mail
from django.core.cache import cache
from django.utils import timezone
from django.db.models import Q, Count
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.http import HttpResponse

from rest_framework import status, generics, viewsets, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import PermissionDenied
from rest_framework.authtoken.models import Token

from .models import (
    UserProfile, Folder, Document, EmailVerificationCode, 
    SystemSetting, DocumentVersion, Comment, Favorite, 
    ViewHistory, ShareLink
)
from .serializers import (
    UserSerializer, RegisterSerializer, FolderSerializer, 
    DocumentSerializer, CommentSerializer, FavoriteSerializer, 
    ViewHistorySerializer
)
from .documents import DocumentIndex

class IsL2OrHigherToModify(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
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
            return Response({'error': '无法删除系统最高管理员！'}, status=403)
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
        is_admin = getattr(user.profile, 'is_system_admin', False) or user_level == 5
        search_query = self.request.query_params.get('search', None)

        if search_query:
            qs = Folder.objects.all() if is_admin else Folder.objects.filter(Q(visibility_level__lte=user_level) | Q(creator=user)).distinct()
            return qs.filter(name__icontains=search_query)

        cache_key = f'folders_list_level_{user_level}_admin_{is_admin}'
        qs_ids = cache.get(cache_key)

        if qs_ids is None:
            qs = Folder.objects.all() if is_admin else Folder.objects.filter(Q(visibility_level__lte=user_level) | Q(creator=user)).distinct()
            qs_ids = list(qs.values_list('id', flat=True))
            cache.set(cache_key, qs_ids, getattr(settings, 'CACHE_TTL', 900))

        return Folder.objects.filter(id__in=qs_ids)

    def perform_create(self, serializer):
        serializer.save(creator=self.request.user)
        cache.clear() 
        
    def perform_update(self, serializer):
        serializer.save()
        cache.clear()

    def perform_destroy(self, instance):
        instance.delete()
        cache.clear()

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

    #  拦截原本用来加载文档内容的 retrieve 方法！
    def retrieve(self, request, *args, **kwargs):
        export_format = request.query_params.get('export_format')
        
        # 1. 如果有导出要求
        if export_format:
            doc = self.get_object() 
            export_format = export_format.lower()
            
            if export_format == 'word':
                docx = DocxDocument()
                docx.add_heading(doc.title, 0)
                for line in (doc.content or '').split('\n'):
                    line = line.strip()
                    if not line: continue
                    if line.startswith('# '): docx.add_heading(line[2:], level=1)
                    elif line.startswith('## '): docx.add_heading(line[3:], level=2)
                    elif line.startswith('### '): docx.add_heading(line[4:], level=3)
                    else: docx.add_paragraph(line)
                response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
                response['Content-Disposition'] = f"attachment; filename*=UTF-8''{quote(doc.title)}.docx"
                docx.save(response)
                return response

            elif export_format == 'pdf':
                html_content = markdown.markdown(doc.content or '', extensions=['tables', 'fenced_code'])
                full_html = f"<html><head><meta charset='utf-8'><style>body{{font-family:'Microsoft YaHei',sans-serif;padding:30px;}}h1{{text-align:center;}}</style></head><body><h1>{doc.title}</h1>{html_content}</body></html>"
                options = {'page-size': 'A4', 'encoding': "UTF-8"}
                try:
                    path_wkhtmltopdf = r'H:\wkhtmltopdf\bin\wkhtmltopdf.exe'
                    config = pdfkit.configuration(wkhtmltopdf=path_wkhtmltopdf)
                    pdf = pdfkit.from_string(full_html, False, options=options, configuration=config)
                    response = HttpResponse(pdf, content_type='application/pdf')
                    response['Content-Disposition'] = f"attachment; filename*=UTF-8''{quote(doc.title)}.pdf"
                    return response
                except Exception as e:
                    return Response({'error': f'PDF生成失败: {str(e)}'}, status=500)

        #  2. 关键修复：这是兜底逻辑！
        # 如果不是导出请求，一定要执行这一行。
        # ⚠️ 注意：它的缩进必须和第 138 行的 "if export_format:" 完全对齐！
        return super().retrieve(request, *args, **kwargs)
    




# ================= 其他函数视图 =================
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
        content = request.data.get('content')
        if not content:
            return Response({'error': '评论内容不能为空'}, status=400)
        Comment.objects.create(document=doc, user=request.user, content=content)
        return Response({'message': '评论成功'})

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def favorite_document(request, doc_id=None):
    if request.method == 'POST':
        if not doc_id: return Response({'error': '缺少文档ID'}, status=400)
        doc = Document.objects.get(id=doc_id)
        fav, created = Favorite.objects.get_or_create(user=request.user, document=doc)
        if not created:
            fav.delete()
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

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def view_history(request, doc_id=None):
    if request.method == 'POST':
        if not doc_id: return Response(status=400)
        doc = Document.objects.get(id=doc_id)
        doc.view_count += 1
        doc.save(update_fields=['view_count'])
        ViewHistory.objects.update_or_create(
            user=request.user, document=doc,
            defaults={'viewed_at': timezone.now()}
        )
        return Response({'message': '记录成功'})
        
    elif request.method == 'GET':
        one_week_ago = timezone.now() - timezone.timedelta(days=7)
        histories = ViewHistory.objects.filter(
            user=request.user, viewed_at__gte=one_week_ago
        ).order_by('-viewed_at')[:20]
        serializer = ViewHistorySerializer(histories, many=True)
        return Response(serializer.data)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def generate_share_link(request, doc_id):
    doc = Document.objects.get(id=doc_id)
    share, created = ShareLink.objects.get_or_create(document=doc, created_by=request.user)
    return Response({'share_uuid': share.id})

@api_view(['GET'])
@permission_classes([AllowAny])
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

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def global_search(request):
    query = request.query_params.get('q', '')
    if not query:
        return Response([])

    user_level = request.user.profile.level if hasattr(request.user, 'profile') else 1
    is_admin = getattr(request.user.profile, 'is_system_admin', False) or user_level == 5

    search = DocumentIndex.search().query("multi_match", query=query, fields=['title^3', 'content'])

    results = []
    for hit in search[:15]:
        if is_admin or hit.visibility_level <= user_level:
            results.append({
                'id': hit.id, 'title': hit.title, 'folder': hit.folder_id,
                'creator': hit.creator_name, 'snippet': hit.content[:80] + '...' if hit.content else '' 
            })

    return Response(results)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def recommend_documents(request, doc_id):
    try:
        current_doc = Document.objects.get(id=doc_id)
    except Document.DoesNotExist:
        return Response({'error': '文档不存在'}, status=404)

    user_level = request.user.profile.level if hasattr(request.user, 'profile') else 1
    is_admin = getattr(request.user.profile, 'is_system_admin', False) or user_level == 5

    if is_admin:
        base_qs = Document.objects.exclude(id=doc_id)
    else:
        base_qs = Document.objects.filter(Q(visibility_level__lte=user_level) | Q(creator=request.user)).exclude(id=doc_id).distinct()

    current_tags = current_doc.tags.all()
    if current_tags.exists():
        recs = base_qs.filter(tags__in=current_tags).annotate(common_tags=Count('tags')).order_by('-common_tags', '-updated_at')[:5]
    else:
        recs = base_qs.filter(folder=current_doc.folder).order_by('-updated_at')[:5]

    data = [{'id': d.id, 'title': d.title, 'updated_at': d.updated_at} for d in recs]
    return Response(data)

