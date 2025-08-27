"""
Tests for User model.
"""

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

User = get_user_model()


@pytest.mark.django_db
class TestUserModel:
    """Test cases for User model."""
    
    def test_create_associate_user(self):
        """Test creating an Associate user."""
        user = User.objects.create_user(
            username='testassociate',
            email='associate@test.com',
            password='testpass123',
            role='Associate'
        )
        
        assert user.username == 'testassociate'
        assert user.email == 'associate@test.com'
        assert user.role == 'Associate'
        assert user.is_associate is True
        assert user.is_manager is False
        assert user.check_password('testpass123')
        assert str(user) == 'testassociate (Associate)'
    
    def test_create_manager_user(self):
        """Test creating a Manager user."""
        user = User.objects.create_user(
            username='testmanager',
            email='manager@test.com',
            password='testpass123',
            role='Manager'
        )
        
        assert user.username == 'testmanager'
        assert user.email == 'manager@test.com'
        assert user.role == 'Manager'
        assert user.is_associate is False
        assert user.is_manager is True
        assert user.check_password('testpass123')
        assert str(user) == 'testmanager (Manager)'
    
    def test_default_role_is_associate(self):
        """Test that default role is Associate."""
        user = User.objects.create_user(
            username='defaultuser',
            email='default@test.com',
            password='testpass123'
        )
        
        assert user.role == 'Associate'
        assert user.is_associate is True
        assert user.is_manager is False
    
    def test_user_has_uuid_primary_key(self):
        """Test that user has UUID as primary key."""
        user = User.objects.create_user(
            username='uuiduser',
            email='uuid@test.com',
            password='testpass123'
        )
        
        assert user.id is not None
        assert len(str(user.id)) == 36  # UUID format
        assert '-' in str(user.id)  # UUID contains hyphens
    
    def test_user_timestamps(self):
        """Test that user has created_at and updated_at timestamps."""
        user = User.objects.create_user(
            username='timestampuser',
            email='timestamp@test.com',
            password='testpass123'
        )
        
        assert user.created_at is not None
        assert user.updated_at is not None
        assert user.created_at <= user.updated_at
