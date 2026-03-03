from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework.authtoken.views import obtain_auth_token
from . import views
from .views import (
    RegisterView, 
    CurrentUserView, 
    FolderViewSet, 
    DocumentViewSet
)

router = DefaultRouter()
router.register(r'folders', FolderViewSet, basename='folder')
router.register(r'documents', DocumentViewSet, basename='document')

urlpatterns = [
    # 基础用户认证模块
    path('register/', RegisterView.as_view()),
    path('login/', views.login_view), 
    path('api-token-auth/', obtain_auth_token), 
    path('user/', CurrentUserView.as_view()), 
    
    # 系统管理模块
    path('manage/users/', views.manage_users),
    path('manage/users/<int:pk>/', views.manage_users), 
    path('manage/transfer-admin/', views.transfer_admin),
    path('send-code/', views.send_reset_code),
    path('reset-password/', views.reset_password),
    path('system-setting/', views.system_setting_view),

    # 文档生态模块 (评论、收藏、分享、历史、推荐等)
    path('documents/<int:doc_id>/versions/', views.get_document_versions),
    path('versions/<int:version_id>/', views.get_single_version),
    path('documents/<int:doc_id>/comments/', views.document_comments),
    path('documents/<int:doc_id>/favorite/', views.favorite_document),
    path('documents/<int:doc_id>/favorite-status/', views.check_favorite_status),
    path('favorites/', views.favorite_document),
    path('documents/<int:doc_id>/view/', views.view_history),
    path('history/', views.view_history),
    path('documents/<int:doc_id>/share/', views.generate_share_link),
    path('share/<uuid:share_uuid>/', views.get_shared_document),
    path('search/', views.global_search),
    path('documents/<int:doc_id>/recommend/', views.recommend_documents),

    # ⚠️ 注意：这里删除了报错的 export 路由，因为现在导出逻辑已经集成在 router 里的 documents 接口中了
    path('', include(router.urls)),
]