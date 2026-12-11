from django.db import models
from django.contrib.auth.models import AbstractUser


class CustomUser(AbstractUser):
    """
    Custom user model extending Django's AbstractUser.
    
    Fields added:
    - role: User role (Lecturer or Administrator)
    
    This allows for future extensibility without modifying the auth system.
    Uses Django's default password hashing (PBKDF2 with SHA256).
    """
    
    ROLE_CHOICES = [
        ('lecturer', 'Lecturer'),
        ('admin', 'Administrator'),
    ]
    
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='lecturer',
        help_text='User role determines what data and functionality they can access'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'User'
        verbose_name_plural = 'Users'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"
    
    def is_lecturer(self):
        return self.role == 'lecturer'
    
    def is_administrator(self):
        return self.role == 'admin'

