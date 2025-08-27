"""
Pytest configuration and fixtures for the ticket management system.
"""

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework.authtoken.models import Token

User = get_user_model()


@pytest.fixture
def api_client():
    """Return an API client instance."""
    return APIClient()


@pytest.fixture
def associate_user(db):
    """Create and return an Associate user."""
    user = User.objects.create_user(
        username='associate_test',
        email='associate@test.com',
        password='testpass123',
        role='Associate'
    )
    return user


@pytest.fixture
def manager_user(db):
    """Create and return a Manager user."""
    user = User.objects.create_user(
        username='manager_test',
        email='manager@test.com',
        password='testpass123',
        role='Manager'
    )
    return user


@pytest.fixture
def authenticated_associate(api_client, associate_user):
    """Return an authenticated API client for Associate user."""
    token, created = Token.objects.get_or_create(user=associate_user)
    api_client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
    return api_client, associate_user


@pytest.fixture
def authenticated_manager(api_client, manager_user):
    """Return an authenticated API client for Manager user."""
    token, created = Token.objects.get_or_create(user=manager_user)
    api_client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
    return api_client, manager_user


@pytest.fixture
def unauthenticated_client(api_client):
    """Return an unauthenticated API client."""
    api_client.credentials()  # Clear any existing credentials
    return api_client
