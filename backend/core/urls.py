from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework.authtoken.views import obtain_auth_token
from . import views
from .views import (
    RegisterView, 
    CurrentUserView, 
    FolderViewSet, 
    DocumentViewSet
    # 🚀 在这里删除了旧的 UserManageViewSet 导入
)

router = DefaultRouter()
router.register(r'folders', FolderViewSet, basename='folder')
router.register(r'documents', DocumentViewSet, basename='document')
# 🚀 在这里删除了旧的 router.register(r'users', ...)

urlpatterns = [
    path('register/', RegisterView.as_view()),
    path('login/', views.login_view), 
    path('api-token-auth/', obtain_auth_token), 
    path('user/', CurrentUserView.as_view()), 
    path('', include(router.urls)),
    
    # 🚀 现在统一使用我们写好的强大函数视图
    path('manage/users/', views.manage_users),
    path('manage/users/<int:pk>/', views.manage_users), 
    
    path('send-code/', views.send_reset_code),
    path('reset-password/', views.reset_password),

    path('system-setting/', views.system_setting_view),

    path('documents/<int:doc_id>/versions/', views.get_document_versions),
    path('versions/<int:version_id>/', views.get_single_version),
    path('manage/transfer-admin/', views.transfer_admin),
    # === 新增模块路由 ===
    path('documents/<int:doc_id>/comments/', views.document_comments),
    path('documents/<int:doc_id>/favorite/', views.favorite_document),
    path('documents/<int:doc_id>/favorite-status/', views.check_favorite_status),
    path('favorites/', views.favorite_document),
    path('documents/<int:doc_id>/view/', views.view_history),
    path('history/', views.view_history),
    
    path('documents/<int:doc_id>/share/', views.generate_share_link),
    path('share/<uuid:share_uuid>/', views.get_shared_document),
]