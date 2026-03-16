from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.decorators import api_view, permission_classes, parser_classes, authentication_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework import status

from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.utils import timezone
from django.http import StreamingHttpResponse
from django.conf import settings
from django.db.models import Count, Sum

import os
import uuid
import json
import csv
import io
import logging
import requests

from .models import User, Scenario, Conversation, Feedback, Voice, Customization, SalesExpertRagFile
from .serializers import (
    UserRegisterSerializer, UserLoginSerializer, UpdateUserProfileSerializer,
    AdminUpdateUserSerializer, ScenarioSerializer, SubmitConversationSerializer,
    FeedbackSerializer, VoiceSerializer, CustomizationSerializer, SalesExpertRagFileSerializer
)
from .utilis import IsAdminUser, upload_to_gcs, delete_from_gcs
from .mail_utils import send_email, registration_email_template
from .services.feedback_service import generate_feedback

# Get User model
User = get_user_model()

# Configuration from settings file
SENDER_EMAIL = settings.EMAIL_HOST_USER
FRONTEND_URL = settings.FRONTEND_URL
OPENAI_API_KEY = settings.OPENAI_API_KEY
ADMIN_NOTIFICATION_EMAIL = settings.ADMIN_NOTIFICATION_EMAIL
BUCKET_NAME = settings.BUCKET_NAME

# Create folder for temporary file uploads
TEMP_DIR = "uploads/images"
os.makedirs(TEMP_DIR, exist_ok=True)


# =============================================================================
# USER REGISTRATION & LOGIN
# =============================================================================

@api_view(['POST'])
@permission_classes([AllowAny])
@authentication_classes([])
def register_user(request):
    """
    Create a new user account
    
    Request body:
    - email: User's email address
    - user_name: Username for login
    - password: Account password
    - languages: List of languages user speaks (e.g., ["english", "spanish"])
    - prefix_flag: Boolean to hide real email/username (optional)
    """
    # Validate incoming data using serializer
    serializer = UserRegisterSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    data = serializer.validated_data

    # Clean up the input data
    email = data["email"].strip().lower()
    username = data["user_name"].strip().lower()
    password = data["password"]
    languages = [lang.strip().lower() for lang in data["languages"]]
    prefix_flag = data.get("prefix_flag", False)

    # Check if email already exists
    if User.objects.filter(email=email).exists():
        return Response(
            {"message": "This email is already registered."},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        # Create new user in database
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            languages=languages,
            prefix_flag=prefix_flag
        )

        # Prepare welcome email
        subject, message = registration_email_template(
            username=user.username,
            email=user.email,
            password=password,
            login_link=FRONTEND_URL
        )

        # Send notification to admin
        send_email(
            to_email=ADMIN_NOTIFICATION_EMAIL,
            subject=f"New User Registered: {user.username}",
            message=message
        )

        return Response(
            {
                "message": "Account created successfully!",
                "user_id": user.id
            },
            status=status.HTTP_201_CREATED
        )

    except Exception as error:
        logging.error(f"Registration error: {str(error)}")
        return Response(
            {"message": f"Registration failed: {str(error)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['POST'])
@permission_classes([AllowAny])
def login_user(request):
    """
    Log in with email/username and password
    
    Returns: JWT access token for authenticated requests
    """
    # Validate login credentials
    serializer = UserLoginSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    # Get credentials from request
    identifier = serializer.validated_data["email"].strip().lower()
    password = serializer.validated_data["password"]

    # Try to find user by email first
    user = None
    try:
        user = User.objects.get(email=identifier)
    except User.DoesNotExist:
        # If not found, try username
        try:
            user = User.objects.get(username=identifier)
        except User.DoesNotExist:
            pass

    # Check if user exists and password is incorrect
    if not user or not user.check_password(password):
        return Response(
            {"message": "Invalid email/username or password"},
            status=status.HTTP_422_UNPROCESSABLE_ENTITY
        )

    try:
        # Update last login timestamp
        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])

        # Generate JWT token for this user
        refresh = RefreshToken.for_user(user)
        access_token = str(refresh.access_token)

        # Prepare user info to send back
        user_info = {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "created_at": user.date_joined,
            "is_admin": user.is_staff
        }

        return Response({
            "access_token": access_token,
            "token_type": "bearer",
            "user": user_info
        })

    except Exception as error:
        logging.error(f"Login error: {str(error)}")
        return Response(
            {"message": "Login failed"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# =============================================================================
# USER MANAGEMENT (Admin & User Profile)
# =============================================================================

@api_view(['GET'])
@permission_classes([IsAuthenticated, IsAdminUser])
@authentication_classes([JWTAuthentication])
def get_all_users(request):
    """
    Get list of all users (Admin only)
    
    Query params:
    - page: Page number (default: 1)
    - page_size: Items per page (default: 10, max: 50)
    """
    try:
        # Get pagination parameters
        page_number = int(request.GET.get('page', 1))
        page_size = int(request.GET.get('page_size', 10))
        
        # Limit page size to maximum 50
        if page_size > 50:
            page_size = 50

        # Get admin users (show these first)
        admin_users = User.objects.filter(is_staff=True).order_by('-date_joined')
        
        # Get regular users
        regular_users = User.objects.filter(is_staff=False).order_by('-date_joined')

        # Paginate only regular users
        paginator = Paginator(regular_users, page_size)
        page_obj = paginator.get_page(page_number)

        users_list = []

        # Add all admin users to response (not paginated)
        for user in admin_users:
            users_list.append({
                "id": user.id,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "username": user.username,
                "email": user.email,
                "is_admin": True,
                "prefix_flag": user.prefix_flag,
                "languages": user.languages or [],
                "created_at": user.date_joined
            })

        # Add paginated regular users
        for user in page_obj:
            # If user has privacy flag, hide real email/username
            displayed_username = user.username
            displayed_email = user.email
            
            if user.prefix_flag:
                displayed_email = f"user_{user.id}@gmail.com"
                displayed_username = f"user_{user.id}"

            users_list.append({
                "id": user.id,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "username": displayed_username,
                "email": displayed_email,
                "is_admin": False,
                "prefix_flag": user.prefix_flag,
                "languages": user.languages or [],
                "created_at": user.date_joined
            })

        return Response({
            "page": page_number,
            "page_size": page_size,
            "total_users": regular_users.count(),
            "total_pages": paginator.num_pages,
            "users": users_list
        })

    except Exception as error:
        return Response(
            {"message": f"Failed to fetch users: {str(error)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
@authentication_classes([JWTAuthentication])
def update_user_profile(request):
    """
    Update logged-in user's profile (currently only password change)
    
    Request body:
    - current_password: Current password for verification
    - new_password: New password to set
    """
    # Validate request data
    serializer = UpdateUserProfileSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    data = serializer.validated_data
    user = request.user

    try:
        # Check if user wants to change password
        if data.get('current_password') and data.get('new_password'):
            # Verify current password is correct
            if not user.check_password(data['current_password']):
                return Response(
                    {"message": "Current password is incorrect"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Set new password
            user.set_password(data['new_password'])
            user.save()

        return Response({"message": "Profile updated successfully"})

    except Exception as error:
        return Response(
            {"message": f"Update failed: {str(error)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['PUT'])
@permission_classes([IsAuthenticated, IsAdminUser])
@authentication_classes([JWTAuthentication])
def admin_update_user(request, user_id):
    """
    Admin can update any user's details
    
    URL param:
    - user_id: ID of user to update
    
    Request body:
    - username: New username (optional)
    - languages: List of languages (optional)
    - prefix_flag: Privacy flag (optional)
    """
    # Validate incoming data
    serializer = AdminUpdateUserSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    data = serializer.validated_data

    # Helper function to check if value is actually provided
    def is_valid_value(value):
        invalid_values = [None, "", "string", [], ["string"]]
        return value not in invalid_values

    # Extract fields
    new_username = data.get('username')
    new_languages = data.get('languages')
    new_prefix_flag = data.get('prefix_flag')

    try:
        # Find the user
        user = User.objects.get(id=user_id)
        
        updated_fields = {}

        # Update username if provided
        if is_valid_value(new_username):
            user.username = new_username
            updated_fields['username'] = new_username

        # Update languages if provided
        if is_valid_value(new_languages):
            user.languages = new_languages
            updated_fields['languages'] = new_languages

        # Update prefix flag if provided
        if new_prefix_flag is not None:
            user.prefix_flag = new_prefix_flag
            updated_fields['prefix_flag'] = new_prefix_flag

        # Check if any field was actually updated
        if not updated_fields:
            return Response(
                {"message": "No valid fields to update"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Save changes to database
        user.save()

        return Response({
            "message": "User updated successfully",
            "updated_fields": updated_fields
        })

    except User.DoesNotExist:
        return Response(
            {"message": "User not found"},
            status=status.HTTP_404_NOT_FOUND
        )
    except Exception as error:
        return Response(
            {"message": f"Update failed: {str(error)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['DELETE'])
@permission_classes([IsAuthenticated, IsAdminUser])
@authentication_classes([JWTAuthentication])
def delete_user(request, user_id):
    """
    Delete a user permanently (Admin only)
    
    URL param:
    - user_id: ID of user to delete
    """
    try:
        user = get_object_or_404(User, id=user_id)
        user.delete()
        
        return Response({"message": "User deleted successfully"})
        
    except Exception as error:
        return Response(
            {"message": f"Failed to delete user: {str(error)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# =============================================================================
# SCENARIOS (Practice Situations)
# =============================================================================

@api_view(['POST'])
@permission_classes([IsAuthenticated, IsAdminUser])
@parser_classes([MultiPartParser, FormParser])
@authentication_classes([JWTAuthentication])
def add_scenario(request):
    """
    Create a new practice scenario (Admin only)
    
    Request body (form-data):
    - card_category: Category name
    - card_title: Scenario title
    - card_image: Image file (optional)
    - description: Short description
    - more_info: Detailed information
    - prompt: AI instructions for this scenario
    - feedback_prompt: Instructions for generating feedback
    - voice_name: AI voice to use
    - language: List of supported languages
    - is_active: Whether scenario is visible to users
    """
    try:
        data = request.data
        uploaded_image = request.FILES.get('card_image')

        # Handle image upload if provided
        image_url = None
        if uploaded_image:
            # Get file extension
            file_extension = uploaded_image.name.split(".")[-1]
            
            # Generate unique filename
            unique_filename = f"{uuid.uuid4()}.{file_extension}"
            temp_file_path = os.path.join(TEMP_DIR, unique_filename)

            # Save file temporarily
            with open(temp_file_path, "wb") as temp_file:
                for chunk in uploaded_image.chunks():
                    temp_file.write(chunk)

            # Upload to Google Cloud Storage
            image_url = upload_to_gcs(temp_file_path, unique_filename)
            
            # Delete temporary file
            os.remove(temp_file_path)

        # Convert is_active string to boolean
        is_active = data.get('is_active', 'false').lower() == 'true'

        # Create scenario in database
        scenario = Scenario.objects.create(
            card_category=data.get('card_category'),
            card_title=data.get('card_title'),
            card_image=image_url,
            description=data.get('description'),
            more_info=data.get('more_info'),
            prompt=data.get('prompt'),
            feedback_prompt=data.get('feedback_prompt'),
            voice_name=data.get('voice_name'),
            language=data.getlist('language'),
            is_active=is_active
        )

        return Response({
            "message": "Scenario created successfully",
            "scenario_id": scenario.id
        })

    except Exception as error:
        return Response(
            {"message": f"Failed to create scenario: {str(error)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['PUT'])
@permission_classes([IsAuthenticated, IsAdminUser])
@parser_classes([MultiPartParser, FormParser])
@authentication_classes([JWTAuthentication])
def update_scenario(request):
    """
    Update an existing scenario (Admin only)
    
    Request body:
    - scenario_id: ID of scenario to update (required)
    - Other fields same as add_scenario (all optional)
    """
    try:
        scenario_id = request.data.get('scenario_id')
        scenario = get_object_or_404(Scenario, id=scenario_id)

        # Helper function to check if value is valid
        def is_valid_field(value):
            invalid_values = [None, "", "string", "undefined", "null"]
            return value not in invalid_values

        # Handle new image upload if provided
        uploaded_image = request.FILES.get('card_image')
        new_image_url = None

        if uploaded_image:
            file_extension = uploaded_image.name.split(".")[-1]
            unique_filename = f"{uuid.uuid4()}.{file_extension}"
            temp_path = os.path.join(TEMP_DIR, unique_filename)

            # Save temporarily
            with open(temp_path, "wb") as temp_file:
                for chunk in uploaded_image.chunks():
                    temp_file.write(chunk)

            # Upload to cloud
            new_image_url = upload_to_gcs(temp_path, unique_filename)
            
            # Delete temp file
            os.remove(temp_path)

        # Update fields only if valid values provided
        if is_valid_field(request.data.get('card_title')):
            scenario.card_title = request.data.get('card_title')

        if is_valid_field(request.data.get('description')):
            scenario.description = request.data.get('description')

        if is_valid_field(request.data.get('more_info')):
            scenario.more_info = request.data.get('more_info')

        if is_valid_field(request.data.get('prompt')):
            scenario.prompt = request.data.get('prompt')

        if is_valid_field(request.data.get('feedback_prompt')):
            scenario.feedback_prompt = request.data.get('feedback_prompt')

        if is_valid_field(request.data.get('voice_name')):
            scenario.voice_name = request.data.get('voice_name')

        if new_image_url:
            scenario.card_image = new_image_url

        # Update languages if provided
        languages_list = request.data.getlist('language')
        if languages_list:
            scenario.language = [lang.strip().lower() for lang in languages_list]

        # Update active status if provided
        if request.data.get('is_active') is not None:
            scenario.is_active = request.data.get('is_active', 'false').lower() == 'true'

        # Save all changes
        scenario.save()

        return Response({"message": "Scenario updated successfully"})

    except Exception as error:
        return Response(
            {"message": f"Failed to update scenario: {str(error)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([IsAuthenticated, IsAdminUser])
@authentication_classes([JWTAuthentication])
def get_all_scenarios(request):
    """
    Get all scenarios (Admin only)
    
    """
    try:
        page_number = int(request.GET.get('page', 1))
        page_size = int(request.GET.get('page_size', 10))
        
        # Limit page size
        if page_size > 50:
            page_size = 50

        # Get all scenarios, newest first
        all_scenarios = Scenario.objects.all().order_by('-created_at')
        
        # Paginate results
        paginator = Paginator(all_scenarios, page_size)
        page_obj = paginator.get_page(page_number)

        # Convert to JSON format
        serializer = ScenarioSerializer(page_obj, many=True)

        return Response({
            "page": page_number,
            "page_size": page_size,
            "total_scenarios": paginator.count,
            "total_pages": paginator.num_pages,
            "scenarios": serializer.data
        })

    except Exception as error:
        return Response(
            {"message": f"Failed to fetch scenarios: {str(error)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([IsAuthenticated])
@authentication_classes([JWTAuthentication])
def get_active_scenarios(request):
    """
    Get scenarios available to current user
    (Only active scenarios in user's languages)
    """
    try:
        page_number = int(request.GET.get('page', 1))
        page_size = int(request.GET.get('page_size', 10))
        
        if page_size > 50:
            page_size = 50

        # Get user's languages
        user_languages = request.user.languages or []
        user_languages = [lang.strip().lower() for lang in user_languages]

        # Get active scenarios
        scenarios = Scenario.objects.filter(is_active=True)

        # Filter by user's languages if specified
        if user_languages:
            scenarios = scenarios.filter(language__overlap=user_languages)

        scenarios = scenarios.order_by('-created_at')

        # Paginate
        paginator = Paginator(scenarios, page_size)
        page_obj = paginator.get_page(page_number)

        serializer = ScenarioSerializer(page_obj, many=True)

        return Response({
            "message": "Scenarios loaded successfully",
            "page": page_number,
            "page_size": page_size,
            "total_scenarios": paginator.count,
            "total_pages": paginator.num_pages,
            "scenarios": serializer.data
        })

    except Exception as error:
        return Response(
            {"message": f"Failed to load scenarios: {str(error)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([IsAuthenticated, IsAdminUser])
@authentication_classes([JWTAuthentication])
def get_scenario(request, scenario_id):
    """
    Get single scenario details (Admin only)
    """
    try:
        scenario = get_object_or_404(Scenario, id=scenario_id)
        serializer = ScenarioSerializer(scenario)
        
        return Response({
            "message": "Scenario found",
            "scenario": serializer.data
        })

    except Exception as error:
        return Response(
            {"message": f"Failed to fetch scenario: {str(error)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['DELETE'])
@permission_classes([IsAuthenticated, IsAdminUser])
@authentication_classes([JWTAuthentication])
def delete_scenario(request, scenario_id):
    """
    Delete a scenario permanently (Admin only)
    
    URL param:
    - scenario_id: ID of scenario to delete
    """
    try:
        scenario = get_object_or_404(Scenario, id=scenario_id)
        scenario.delete()
        
        return Response({"message": "Scenario deleted successfully"})

    except Exception as error:
        return Response(
            {"message": f"Failed to delete scenario: {str(error)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# =============================================================================
# OPENAI REALTIME TOKEN
# =============================================================================

@api_view(['POST'])
def get_ephemeral_token(request, scenario_id):
    """
    Get temporary token to connect to OpenAI Realtime API
    This token allows frontend to have voice conversation with AI
    
    """
    # Setup headers for OpenAI API request
    request_headers = {
        "Authorization": f"Bearer {OPENAI_API_KEY}",
        "Content-Type": "application/json",
        "OpenAI-Beta": "webrtc"
    }

    try:
        # Get scenario details
        scenario = get_object_or_404(Scenario, id=scenario_id)

        # Make sure scenario has a voice assigned
        if not scenario.voice_name:
            return Response(
                {"message": "This scenario doesn't have a voice assigned"},
                status=status.HTTP_404_NOT_FOUND
            )

        # Get first language from scenario
        if isinstance(scenario.language, list) and scenario.language:
            language = scenario.language[0]
        else:
            language = "english"

        # Prepare configuration for OpenAI
        api_request_body = {
            "model": "gpt-4o-realtime-preview-2024-12-17",
            "voice": scenario.voice_name,
            "modalities": ["audio", "text"],
            "instructions": scenario.prompt.format(language=language),
            "input_audio_transcription": {
                "language": "en",
                "model": "whisper-1"
            }
        }

        # Call OpenAI API to create session
        response = requests.post(
            "https://api.openai.com/v1/realtime/sessions",
            headers=request_headers,
            json=api_request_body
        )

        # Check if request was successful
        response.raise_for_status()
        response_data = response.json()

        # Extract the temporary token
        temporary_token = response_data.get("client_secret", {}).get("value")

        if not temporary_token:
            return Response(
                {"message": "OpenAI didn't return a token"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        return Response({"ephemeral_token": temporary_token})

    except requests.exceptions.HTTPError:
        return Response(
            {"message": f"OpenAI API error: {response.text}"},
            status=response.status_code
        )
    except Exception as error:
        return Response(
            {"message": f"Failed to get token: {str(error)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

# ==================================================
# CONVERSATIONS
# ==================================================

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def submit_conversation(request):
    """
    Creates a new conversation record with transcription data.
    Generates AI feedback for the conversation.
    """
    serializer = SubmitConversationSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    data = serializer.validated_data
    scenario = get_object_or_404(Scenario, id=data['scenario_id'])

    # Prepare transcription with timestamp conversion
    transcription_data = _prepare_transcription_data(data['transcription'])

    conversation = Conversation.objects.create(
        user=request.user,
        scenario=scenario,
        started_at=data['started_at'],
        ended_at=data['ended_at'],
        call_time=data['call_time'],
        transcription=transcription_data
    )

    # Try to generate feedback, use fallback if it fails
    feedback_data = _get_feedback_or_fallback(conversation.id)

    scenario_title = _clean_text(scenario.card_title)
    scenario_language = _extract_language(scenario.language)

    return Response({
        "conversation_id": conversation.id,
        "scenario_used": scenario_title,
        "scenario_language": scenario_language,
        "feedback": feedback_data
    }, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_my_conversations(request):
    """Fetches paginated conversations for the logged-in user."""
    page = int(request.GET.get('page', 1))
    page_size = min(int(request.GET.get('page_size', 10)), 50)

    conversations = (
        Conversation.objects
        .filter(user=request.user)
        .select_related('scenario')
        .prefetch_related('feedback')
        .order_by('-started_at')
    )

    if not conversations.exists():
        return Response(
            {"message": "No conversations found"},
            status=status.HTTP_404_NOT_FOUND
        )

    paginator = Paginator(conversations, page_size)
    page_obj = paginator.get_page(page)

    conversations_data = [_format_conversation(conv) for conv in page_obj]

    return Response({
        "page": page,
        "page_size": page_size,
        "total_conversations": paginator.count,
        "total_pages": paginator.num_pages,
        "conversations": conversations_data,
    }, status=status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_conversations_by_user(request, user_id):
    """Fetches paginated conversations for a specific user."""
    page = int(request.GET.get('page', 1))
    page_size = min(int(request.GET.get('page_size', 10)), 50)

    conversations = (
        Conversation.objects
        .filter(user_id=user_id)
        .select_related('scenario')
        .prefetch_related('feedback')
        .order_by('-started_at')
    )

    if not conversations.exists():
        return Response(
            {"message": "No conversations found for this user"},
            status=status.HTTP_404_NOT_FOUND
        )

    paginator = Paginator(conversations, page_size)
    page_obj = paginator.get_page(page)

    conversations_data = [_format_conversation(conv) for conv in page_obj]

    return Response({
        "page": page,
        "page_size": page_size,
        "total_conversations": paginator.count,
        "total_pages": paginator.num_pages,
        "conversations": conversations_data,
    }, status=status.HTTP_200_OK)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def delete_conversation(request, conversation_id):
    """Deletes a conversation and its associated feedback."""
    conversation = get_object_or_404(Conversation, id=conversation_id)
    conversation.delete()
    return Response({"message": "Conversation and feedback deleted successfully."})


# ==================================================
# VOICES
# ==================================================

@api_view(['POST'])
@permission_classes([IsAuthenticated, IsAdminUser])
def add_voice(request):
    """Creates a new voice or returns existing one."""
    voice_name = request.data.get('voice_name', '').strip().lower()
    
    if not voice_name:
        return Response(
            {"message": "Voice name is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    voice, created = Voice.objects.get_or_create(name=voice_name)
    
    message = "Voice successfully added" if created else "Voice already exists"
    return Response({
        "message": message,
        "voice_id": voice.id
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated, IsAdminUser])
def get_all_voices(request):
    """Returns all available voices."""
    voices = Voice.objects.all()
    
    if not voices.exists():
        return Response(
            {"message": "No voices found"},
            status=status.HTTP_404_NOT_FOUND
        )

    serializer = VoiceSerializer(voices, many=True)
    return Response({
        "message": "Voices fetched successfully",
        "voices": serializer.data
    })


# ==================================================
# CUSTOMIZATION
# ==================================================

@api_view(['GET', 'PUT'])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
def customization_view(request):
    """Handles GET and PUT for platform customization."""
    if request.method == 'GET':
        return _get_customization()
    
    if not request.user.is_staff:
        return Response(
            {"detail": "Admin only"},
            status=status.HTTP_403_FORBIDDEN
        )
    
    return _update_customization(request)


def _get_customization():
    """Returns current customization settings."""
    customization = Customization.objects.first()
    
    if not customization:
        return Response(
            {"message": "No customization set yet"},
            status=404
        )

    serializer = CustomizationSerializer(customization)
    return Response(serializer.data)


def _update_customization(request):
    """Updates platform customization including colors and file uploads."""
    customization, _ = Customization.objects.get_or_create(id=1)

    # Update name if provided
    if request.data.get('name'):
        customization.name = request.data['name']

    # Update color fields
    color_fields = [
        'primary', 'secondary', 'font', 'backgroundDefault', 'backgroundDark',
        'backgroundSecondary', 'card', 'divider', 'inputBorder', 'tableHeadBg',
        'tableHeadText', 'primary_default', 'secondary_default'
    ]

    updated_colors = {}
    for field in color_fields:
        value = request.data.get(field)
        if value and value != "string":
            updated_colors[field] = value

    if updated_colors:
        customization.color = {**(customization.color or {}), **updated_colors}

    # Handle file uploads
    favicon = request.FILES.get('favicon')
    if favicon:
        url = _upload_file_to_gcs(favicon, customization.favicon_filename)
        customization.favicon = url
        customization.favicon_filename = url.split("/")[-1]

    logo = request.FILES.get('logo')
    if logo:
        url = _upload_file_to_gcs(logo, customization.logo_filename)
        customization.logo = url
        customization.logo_filename = url.split("/")[-1]

    customization.save()

    return Response({
        "message": "Customization updated successfully",
        "name": customization.name,
        "favicon": customization.favicon,
        "logo": customization.logo,
        "color": customization.color,
    }, status=200)


# ==================================================
# SALES EXPERT RAG FILES
# ==================================================

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def sales_expert_rag_files(request):
    """Handles GET and POST for sales expert RAG files."""
    if request.method == 'GET':
        files = SalesExpertRagFile.objects.filter(user=request.user)
        serializer = SalesExpertRagFileSerializer(files, many=True)
        return Response(serializer.data)

    serializer = SalesExpertRagFileSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save(user=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# ==================================================
# FEEDBACK
# ==================================================

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def generate_feedback_view(request, conversation_id):
    """Generates feedback for a specific conversation."""
    feedback_data = generate_feedback(conversation_id)

    if feedback_data.get("summary") == "Error generating feedback":
        return Response(
            {"message": "Error generating feedback"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

    try:
        feedback = Feedback.objects.get(conversation_id=conversation_id)
    except Feedback.DoesNotExist:
        return Response(
            {"message": "Feedback not found for this conversation."},
            status=status.HTTP_404_NOT_FOUND
        )

    serializer = FeedbackSerializer(feedback)
    return Response(serializer.data, status=status.HTTP_200_OK)


# ==================================================
# ANALYTICS
# ==================================================

@api_view(['GET'])
@permission_classes([IsAuthenticated, IsAdminUser])
def get_admin_analytics(request):
    """Returns basic analytics for admin dashboard."""
    total_users = User.objects.filter(is_staff=False).count()
    total_active_scenarios = Scenario.objects.filter(is_active=True).count()

    most_used_scenario = _get_most_used_scenario()

    return Response({
        "message": "Analytics fetched successfully",
        "total_users": total_users,
        "total_active_scenarios": total_active_scenarios,
        "most_used_scenario": most_used_scenario,
        "users_per_language": [],
        "active_scenarios_per_language": [],
        "top_users_detailed": [],
    }, status=status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([IsAuthenticated, IsAdminUser])
def get_users_last_login(request):
    """Returns paginated list of users with their last login times."""
    page_number = _get_int_param(request, 'page', 1)
    page_size = min(_get_int_param(request, 'page_size', 10), 50)

    users = User.objects.filter(is_staff=False).order_by('-last_login')
    paginator = Paginator(users, page_size)

    try:
        page_obj = paginator.page(page_number)
    except (EmptyPage, PageNotAnInteger):
        page_obj = paginator.page(1)
        page_number = 1

    users_data = [_format_user_login(user) for user in page_obj]

    return Response({
        "page": page_number,
        "page_size": page_size,
        "total_users": paginator.count,
        "total_pages": paginator.num_pages,
        "users": users_data,
    }, status=status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([IsAuthenticated, IsAdminUser])
def download_full_report(request):
    """Generates a CSV report with all platform data."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)

    # Write users data
    _write_users_to_csv(writer)
    writer.writerow([])

    # Write conversations data
    _write_conversations_to_csv(writer)
    writer.writerow([])

    # Write feedback data
    _write_feedback_to_csv(writer)

    buffer.seek(0)
    response = StreamingHttpResponse(
        (buffer.getvalue(),),
        content_type="text/csv"
    )
    response['Content-Disposition'] = 'attachment; filename=platform_report.csv'
    return response


# ==================================================
# HELPER FUNCTIONS
# ==================================================

def _prepare_transcription_data(transcription):
    """Converts datetime objects to ISO format strings in transcription."""
    result = []
    for turn in transcription:
        turn_copy = turn.copy()
        timestamp = turn_copy.get("timestamp")
        if timestamp and hasattr(timestamp, 'isoformat'):
            turn_copy["timestamp"] = timestamp.isoformat()
        result.append(turn_copy)
    return result


def _get_feedback_or_fallback(conversation_id):
    """Attempts to generate feedback, returns error dict on failure."""
    try:
        return generate_feedback(conversation_id)
    except Exception as e:
        logging.error(f"Feedback generation failed: {e}")
        return {
            "summary": "Error generating feedback",
            "scores": {}
        }


def _clean_text(text):
    """Removes quotes and extra whitespace from text."""
    if not text:
        return ""
    return str(text).replace('"', '').replace("'", "").strip()


def _extract_language(language_field):
    """Extracts and cleans language string from various formats."""
    if not language_field:
        return "english"

    if isinstance(language_field, list) and language_field:
        lang = str(language_field[0])
    else:
        lang = str(language_field)

    return (
        lang.replace('"', '')
        .replace("'", "")
        .replace("(can repeat for multiple langs)", "")
        .strip()
    )


def _format_conversation(conversation):
    """Formats a conversation object for API response."""
    feedback_data = None
    if hasattr(conversation, 'feedback'):
        feedback_data = {
            "id": conversation.feedback.id,
            "summary": conversation.feedback.summary,
            "scores": conversation.feedback.scores,
            "created_at": conversation.feedback.created_at,
        }

    return {
        "id": conversation.id,
        "user_id": conversation.user.id,
        "scenario_id": conversation.scenario.id if conversation.scenario else None,
        "started_at": conversation.started_at,
        "ended_at": conversation.ended_at,
        "transcription": conversation.transcription,
        "scenario": {
            "card_title": conversation.scenario.card_title if conversation.scenario else None,
            "card_category": conversation.scenario.card_category if conversation.scenario else None,
        },
        "feedback": feedback_data,
    }


def _upload_file_to_gcs(file_obj, old_filename=None):
    """Uploads a file to Google Cloud Storage, removing old file if exists."""
    if old_filename:
        try:
            delete_from_gcs(old_filename)
        except Exception:
            pass

    ext = file_obj.name.split(".")[-1]
    new_filename = f"{uuid.uuid4()}.{ext}"
    temp_path = os.path.join("uploads", new_filename)

    os.makedirs("uploads", exist_ok=True)

    with open(temp_path, "wb") as f:
        for chunk in file_obj.chunks():
            f.write(chunk)

    url = upload_to_gcs(temp_path, new_filename)
    os.remove(temp_path)

    return url


def _get_most_used_scenario():
    """Returns the most frequently used scenario based on total call time."""
    conversations = (
        Conversation.objects
        .filter(scenario__isnull=False)
        .select_related('scenario')
    )

    if not conversations.exists():
        return None

    stats = (
        conversations
        .values('scenario__id', 'scenario__card_title', 'scenario__language')
        .annotate(
            usage_count=Count('id'),
            total_seconds=Sum('call_time'),
        )
        .order_by('-total_seconds')
        .first()
    )

    if not stats:
        return None

    return {
        "scenario_id": stats['scenario__id'],
        "card_title": stats['scenario__card_title'],
        "language": stats['scenario__language'],
        "usage_count": stats['usage_count'],
        "total_seconds": stats['total_seconds'] or 0,
    }


def _get_int_param(request, key, default):
    """Safely extracts integer parameter from request."""
    try:
        return int(request.GET.get(key, default))
    except (TypeError, ValueError):
        return default


def _format_user_login(user):
    """Formats user object with login info for API response."""
    last_login = "never"
    if user.last_login:
        last_login = user.last_login.strftime("%Y-%m-%d %H:%M:%S")

    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "languages": user.languages,
        "last_login": last_login,
    }


def _write_users_to_csv(writer):
    """Writes users table to CSV."""
    users = User.objects.all().values(
        'id', 'username', 'email', 'languages', 'is_staff', 'prefix_flag'
    )

    writer.writerow(["=== USERS TABLE ==="])
    writer.writerow(["id", "username", "email", "languages", "is_admin", "prefix_flag"])
    
    for user in users:
        writer.writerow([
            user['id'],
            user['username'],
            user['email'],
            json.dumps(user['languages']),
            user['is_staff'],
            user['prefix_flag'],
        ])


def _write_conversations_to_csv(writer):
    """Writes conversations table to CSV."""
    conversations = Conversation.objects.all().values(
        'id', 'user_id', 'scenario_id', 'transcription', 'call_time'
    )

    writer.writerow(["=== CONVERSATIONS TABLE ==="])
    writer.writerow(["id", "user_id", "scenario_id", "transcription", "call_time"])
    
    for conv in conversations:
        transcription = ""
        if conv['transcription']:
            transcription = json.dumps(conv['transcription'])

        writer.writerow([
            conv['id'],
            conv['user_id'],
            conv['scenario_id'],
            transcription,
            conv['call_time'],
        ])


def _write_feedback_to_csv(writer):
    """Writes feedback table to CSV."""
    feedback = Feedback.objects.all().values(
        'id', 'conversation_id', 'summary', 'scores'
    )

    writer.writerow(["=== FEEDBACK TABLE ==="])
    writer.writerow(["id", "conversation_id", "summary", "scores"])
    
    for fb in feedback:
        writer.writerow([
            fb['id'],
            fb['conversation_id'],
            fb['summary'],
            json.dumps(fb['scores']),
        ])            