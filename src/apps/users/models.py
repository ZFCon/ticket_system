"""
User models for the ticket management system.
"""

import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    Custom User model with role-based permissions.
    """
    
    # Role constants
    ROLE_ASSOCIATE = 'Associate'
    ROLE_MANAGER = 'Manager'
    
    ROLE_CHOICES = [
        (ROLE_ASSOCIATE, 'Associate'),
        (ROLE_MANAGER, 'Manager'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_ASSOCIATE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'users'
        verbose_name = 'User'
        verbose_name_plural = 'Users'
    
    def __str__(self):
        return f"{self.username} ({self.role})"
    
    @property
    def is_associate(self):
        """Check if user is an Associate."""
        return self.role == 'Associate'
    
    @property
    def is_manager(self):
        """Check if user is a Manager."""
        return self.role == 'Manager'
