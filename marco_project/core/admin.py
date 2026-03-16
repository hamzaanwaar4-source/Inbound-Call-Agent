from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, Scenario, Conversation, Feedback, Voice, Customization, SalesExpertRagFile

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'is_staff', 'prefix_flag', 'date_joined')
    list_filter = ('is_staff', 'is_superuser', 'is_active', 'prefix_flag', 'date_joined')
    search_fields = ('username', 'email', 'first_name', 'last_name')
    ordering = ('-date_joined',)
    
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Custom Fields', {'fields': ('languages', 'prefix_flag')}),  # Removed 'last_login'
    )

@admin.register(Scenario)
class ScenarioAdmin(admin.ModelAdmin):
    list_display = ('card_title', 'card_category', 'voice_name', 'is_active', 'created_at')
    list_filter = ('is_active', 'card_category', 'created_at')
    search_fields = ('card_title', 'card_category', 'description')
    ordering = ('-created_at',)

@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'scenario', 'started_at', 'call_time')
    list_filter = ('started_at', 'scenario')
    search_fields = ('user__username', 'user__email', 'scenario__card_title')
    ordering = ('-started_at',)

@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ('id', 'conversation', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('conversation__user__username', 'summary')
    ordering = ('-created_at',)

@admin.register(Voice)
class VoiceAdmin(admin.ModelAdmin):
    list_display = ('name', 'created_at')
    search_fields = ('name',)
    ordering = ('name',)

@admin.register(Customization)
class CustomizationAdmin(admin.ModelAdmin):
    list_display = ('name', 'created_at', 'updated_at')
    ordering = ('-updated_at',)

@admin.register(SalesExpertRagFile)
class SalesExpertRagFileAdmin(admin.ModelAdmin):
    list_display = ('filename', 'user', 'category', 'file_type', 'uploaded_at')
    list_filter = ('category', 'file_type', 'uploaded_at')
    search_fields = ('filename', 'user__username', 'category')
    ordering = ('-uploaded_at',)