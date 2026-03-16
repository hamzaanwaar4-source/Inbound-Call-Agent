from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone

class User(AbstractUser):
    email = models.EmailField(unique=True)
    languages = models.JSONField(default=list)
    prefix_flag = models.BooleanField(default=False)
    last_login = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

class Voice(models.Model):
    name = models.CharField(max_length=100, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.name

class Scenario(models.Model):
    card_category = models.TextField()
    card_title = models.CharField(max_length=255)
    card_image = models.TextField(null=True, blank=True)
    description = models.TextField()
    more_info = models.TextField(null=True, blank=True)
    prompt = models.TextField()
    feedback_prompt = models.TextField()
    voice_name = models.CharField(max_length=100, null=True, blank=True)
    language = models.JSONField(default=list)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return self.card_title

class Conversation(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    scenario = models.ForeignKey(Scenario, on_delete=models.SET_NULL, null=True)
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)
    call_time = models.IntegerField(null=True, blank=True)  
    transcription = models.JSONField(null=True, blank=True)
    
    def __str__(self):
        return f"Conversation {self.id} - {self.user.username}"

class Feedback(models.Model):
    conversation = models.OneToOneField(Conversation, on_delete=models.CASCADE)
    summary = models.TextField()
    scores = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Feedback for Conversation {self.conversation.id}"

class SalesExpertRagFile(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    category = models.TextField()
    filename = models.TextField()
    file_type = models.TextField()
    file_hash = models.TextField(unique=True)  # global unique content hash
    file = models.FileField(upload_to="sales_rag/", null=True, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.filename} - {self.user.username}"

class Customization(models.Model):
    name = models.TextField()
    favicon = models.TextField(null=True, blank=True)
    logo = models.TextField(null=True, blank=True)
    favicon_filename = models.TextField(null=True, blank=True)
    logo_filename = models.TextField(null=True, blank=True)
    color = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name_plural = "Customizations"  
        # human readable plural form
    
    def __str__(self):
        return self.name
