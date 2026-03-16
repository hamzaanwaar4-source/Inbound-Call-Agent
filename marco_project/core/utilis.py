import os
import bcrypt
from django.contrib.auth import get_user_model
from django.http import JsonResponse
from rest_framework.permissions import BasePermission
from google.cloud import storage
from django.conf import settings

User = get_user_model()

def error_response(message, status_code=400):
    return JsonResponse({"error": message}, status=status_code)

class IsAdminUser(BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.is_staff

def hash_password(password):
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def check_password(password, hashed):
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))

def upload_to_gcs(file_path: str, destination_blob_name: str) -> str:
    """Upload a file from local path to GCS and return its public URL."""
    try:
        storage_client = storage.Client()
        bucket = storage_client.bucket(settings.BUCKET_NAME)
        blob = bucket.blob(destination_blob_name)
        
        blob.upload_from_filename(file_path)
        blob.make_public()
        
        return blob.public_url
    except Exception as e:
        raise Exception(f"GCS upload failed: {str(e)}")

def delete_from_gcs(uuid_filename: str) -> bool:
    """Delete file from GCS using UUID filename."""
    try:
        storage_client = storage.Client()
        bucket = storage_client.bucket(settings.BUCKET_NAME)
        blob = bucket.blob(uuid_filename)
        blob.delete()
        return True
    except Exception as e:
        raise Exception(f"GCS delete failed: {str(e)}")