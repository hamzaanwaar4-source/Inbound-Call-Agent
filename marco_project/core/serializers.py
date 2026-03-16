from rest_framework import serializers
from django.contrib.auth import authenticate
from .models import User, Scenario, Conversation, Feedback, Voice, Customization, SalesExpertRagFile
from datetime import datetime

class UserRegisterSerializer(serializers.Serializer):
    user_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    languages = serializers.ListField(child=serializers.CharField())
    prefix_flag = serializers.BooleanField(default=False)

class UserLoginSerializer(serializers.Serializer):
    email = serializers.CharField()
    password = serializers.CharField(write_only=True)

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'languages', 'is_staff', 'prefix_flag', 'created_at', 'last_login']
        read_only_fields = ['id', 'created_at']

class UpdateUserProfileSerializer(serializers.Serializer):
    current_password = serializers.CharField(required=False, allow_blank=True)
    new_password = serializers.CharField(required=False, allow_blank=True)

class AdminUpdateUserSerializer(serializers.Serializer):
    username = serializers.CharField(required=False, allow_blank=True)
    languages = serializers.ListField(child=serializers.CharField(), required=False)
    prefix_flag = serializers.BooleanField(required=False)

class ScenarioSerializer(serializers.ModelSerializer):
    class Meta:
        model = Scenario
        fields = '__all__'

class TranscriptTurnSerializer(serializers.Serializer):
    speaker = serializers.CharField()
    text = serializers.CharField()
    timestamp = serializers.DateTimeField()

class SubmitConversationSerializer(serializers.Serializer):
    started_at = serializers.DateTimeField()
    ended_at = serializers.DateTimeField()
    transcription = TranscriptTurnSerializer(many=True)
    scenario_id = serializers.IntegerField()
    call_time = serializers.IntegerField()

class ConversationSerializer(serializers.ModelSerializer):
    scenario_title = serializers.CharField(source='scenario.card_title', read_only=True)
    scenario_category = serializers.CharField(source='scenario.card_category', read_only=True)
    
    class Meta:
        model = Conversation
        fields = '__all__'

class FeedbackSerializer(serializers.ModelSerializer):
    class Meta:
        model = Feedback
        fields = '__all__'

class VoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Voice
        fields = '__all__'

class CustomizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customization
        fields = '__all__'

class SalesExpertRagFileSerializer(serializers.ModelSerializer):
    class Meta:
        model = SalesExpertRagFile
        fields = [
            "id",
            "category",
            "filename",
            "file_type",
            "file_hash",
            "file",
            "uploaded_at",
        ]
