from django.urls import path
from . import views
from .views import (
    sales_expert_rag_files,
    generate_feedback_view,
)

urlpatterns = [
    # Authentication
    path('register/', views.register_user, name='register_user'),
    path('login/', views.login_user, name='login_user'),
    
    # User Management
    path('admin1/users/all/', views.get_all_users, name='get_all_users'),
    path('user/update-profile/', views.update_user_profile, name='update_user_profile'),
    path('users/update/<int:user_id>/', views.admin_update_user, name='admin_update_user'),
    path('delete-user/<int:user_id>/', views.delete_user, name='delete_user'),
    
    # Scenarios
    path('add-scenario/', views.add_scenario, name='add_scenario'),
    path('update-scenario/', views.update_scenario, name='update_scenario'),
    path('all-scenarios/', views.get_all_scenarios, name='get_all_scenarios'),
    path('get-scenario/<int:scenario_id>/', views.get_scenario, name='get_scenario'),
    path('get-active-scenarios/', views.get_active_scenarios, name='get_active_scenarios'),
    path('delete-scenario/<int:scenario_id>/', views.delete_scenario, name='delete_scenario'),
    
    # Realtime Token
    path('get-token/<int:scenario_id>/', views.get_ephemeral_token, name='get_ephemeral_token'),
    
    # Conversations
    path('conversations/submit/', views.submit_conversation, name='submit_conversation'),
    path('conversations/my/', views.get_my_conversations, name='get_my_conversations'),
    path('conversations/user/<int:user_id>/', views.get_conversations_by_user, name='get_conversations_by_user'),
    path('conversations/delete/<int:conversation_id>/', views.delete_conversation, name='delete_conversation'),
    
    # Voices
    path('add-voice/', views.add_voice, name='add_voice'),
    path('all-voices/', views.get_all_voices, name='get_all_voices'),
    
    # Customization (GET + PUT on same endpoint)
    path('customization/', views.customization_view, name='customization'),

    # RAG Files
    path('rag-files/', sales_expert_rag_files, name='sales_expert_rag_files'),
    path('generate-feedback/<int:conversation_id>/', generate_feedback_view, name='generate_feedback'),

    # Analytics
    path('api/admin/analytics/', views.get_admin_analytics, name='get_admin_analytics'),
    path('api/admin/users/last-login/', views.get_users_last_login, name='get_users_last_login'),
    path('api/admin/download-report/', views.download_full_report, name='download_full_report'),
]
