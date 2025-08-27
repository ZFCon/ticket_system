"""
Comprehensive test cases for ticket endpoints.
"""

import pytest
from datetime import date, timedelta
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework import status
from unittest.mock import patch

from apps.tickets.models import Ticket, TicketHistory
from tests.factories import (
    AssociateUserFactory, ManagerUserFactory, TicketFactory,
    DraftTicketFactory, ReviewTicketFactory, PendingTicketFactory,
    TicketHistoryFactory
)

User = get_user_model()


@pytest.mark.django_db
class TestTicketEndpoints:
    """Test all ticket endpoints comprehensively"""

    def test_ticket_list_endpoint_coverage(self, authenticated_manager):
        """Test complete ticket list endpoint functionality"""
        client, manager = authenticated_manager
        
        # Create test data
        associate1 = AssociateUserFactory()
        associate2 = AssociateUserFactory()
        
        # Different tickets with various attributes
        ticket1 = DraftTicketFactory(created_by=associate1, severity='High')
        ticket2 = PendingTicketFactory(created_by=associate2, severity='Medium')
        ticket3 = TicketFactory(created_by=associate1, is_deleted=True)
        
        url = reverse('tickets:ticket-list-create')
        
        # Test basic list
        response = client.get(url)
        assert response.status_code == status.HTTP_200_OK
        assert 'results' in response.data
        assert 'count' in response.data
        
        # Test pagination
        assert 'next' in response.data
        assert 'previous' in response.data
        
        # Test filtering by severity
        response = client.get(url, {'severity': 'High'})
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data['results']) == 1
        
        # Test filtering by status
        response = client.get(url, {'status': 'Draft'})
        assert response.status_code == status.HTTP_200_OK
        
        # Test filtering by created_by
        response = client.get(url, {'created_by': associate1.id})
        assert response.status_code == status.HTTP_200_OK
        
        # Test search functionality
        response = client.get(url, {'search': ticket1.title.split()[0]})
        assert response.status_code == status.HTTP_200_OK
        
        # Test year filter
        current_year = date.today().year
        response = client.get(url, {'year': current_year})
        assert response.status_code == status.HTTP_200_OK
        
        # Test include_deleted filter
        response = client.get(url, {'include_deleted': 'true'})
        assert response.status_code == status.HTTP_200_OK
        deleted_ticket_ids = [t['id'] for t in response.data['results']]
        assert str(ticket3.id) in deleted_ticket_ids

    def test_ticket_create_endpoint_coverage(self, authenticated_associate):
        """Test complete ticket creation functionality"""
        client, user = authenticated_associate
        url = reverse('tickets:ticket-list-create')
        
        # Test successful creation with all fields
        with patch('apps.ai_integration.services.ai_service.predict_severity') as mock_ai:
            mock_ai.return_value = 'High'
            
            data = {
                'title': 'Test Ticket Creation',
                'description': 'Detailed description of the issue',
                'severity': 'Medium',
                'due_date': (date.today() + timedelta(days=14)).isoformat()
            }
            
            response = client.post(url, data, format='json')
            
            assert response.status_code == status.HTTP_201_CREATED
            assert response.data['title'] == data['title']
            assert response.data['description'] == data['description']
            assert response.data['severity'] == data['severity']
            assert response.data['ai_suggested_severity'] == 'High'
            
            # Verify database state
            ticket = Ticket.objects.get(id=response.data['id'])
            assert ticket.created_by == user
            assert ticket.status == 'Draft'
            assert ticket.ticket_number.startswith(f'TKT-{date.today().year}-')

        # Test creation with minimal fields
        data = {
            'title': 'Minimal Ticket',
            'description': 'Basic description',
            'due_date': (date.today() + timedelta(days=7)).isoformat()
        }
        
        response = client.post(url, data, format='json')
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data['severity'] == 'Medium'  # Default value

        # Test validation errors
        invalid_data = {
            'title': '',  # Required field empty
            'description': 'Test',
            'severity': 'InvalidSeverity',
            'due_date': 'invalid-date'
        }
        
        response = client.post(url, invalid_data, format='json')
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert 'title' in response.data
        
        # Test AI service failure handling
        with patch('apps.ai_integration.services.ai_service.predict_severity') as mock_ai:
            mock_ai.side_effect = Exception('AI service down')
            
            data = {
                'title': 'AI Test Ticket',
                'description': 'Test AI failure',
                'due_date': (date.today() + timedelta(days=7)).isoformat()
            }
            
            response = client.post(url, data, format='json')
            assert response.status_code == status.HTTP_201_CREATED
            assert response.data['ai_suggested_severity'] == 'medium'  # Fallback

    def test_ticket_detail_endpoint_coverage(self, authenticated_associate):
        """Test complete ticket detail endpoint functionality"""
        client, user = authenticated_associate
        
        # Create test ticket with history
        ticket = TicketFactory(created_by=user)
        history = TicketHistoryFactory(ticket=ticket, action_type='created')
        
        url = reverse('tickets:ticket-detail', kwargs={'uuid': ticket.id})
        
        # Test successful retrieval
        response = client.get(url)
        assert response.status_code == status.HTTP_200_OK
        assert response.data['id'] == str(ticket.id)
        assert response.data['title'] == ticket.title
        assert response.data['description'] == ticket.description
        assert response.data['severity'] == ticket.severity
        assert response.data['status'] == ticket.status
        assert response.data['created_by'] == str(ticket.created_by)
        assert 'history' in response.data
        
        # Test update functionality
        update_data = {
            'title': 'Updated Ticket Title',
            'description': 'Updated description with more details',
            'due_date': (date.today() + timedelta(days=21)).isoformat()
        }
        
        response = client.patch(url, update_data, format='json')
        assert response.status_code == status.HTTP_200_OK
        assert response.data['title'] == update_data['title']
        
        # Verify database update
        ticket.refresh_from_db()
        assert ticket.title == update_data['title']
        assert ticket.description == update_data['description']
        
        # Test partial update
        partial_data = {'title': 'Partially Updated Title'}
        response = client.patch(url, partial_data, format='json')
        assert response.status_code == status.HTTP_200_OK
        assert response.data['title'] == partial_data['title']
        # Description should remain unchanged
        assert response.data['description'] == update_data['description']

    def test_ticket_delete_endpoint_coverage(self, authenticated_associate):
        """Test complete ticket deletion functionality"""
        client, user = authenticated_associate
        
        # Test successful soft delete
        draft_ticket = DraftTicketFactory(created_by=user)
        url = reverse('tickets:ticket-detail', kwargs={'uuid': draft_ticket.id})
        
        response = client.delete(url)
        assert response.status_code == status.HTTP_204_NO_CONTENT
        
        # Verify soft delete
        draft_ticket.refresh_from_db()
        assert draft_ticket.is_deleted is True
        
        # Verify ticket no longer appears in default queryset
        assert draft_ticket not in Ticket.objects.all()
        assert draft_ticket in Ticket.objects.with_deleted()
        
        # Test deletion forbidden for pending status
        pending_ticket = PendingTicketFactory(created_by=user)
        url = reverse('tickets:ticket-detail', kwargs={'uuid': pending_ticket.id})
        
        response = client.delete(url)
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert 'Cannot delete ticket in current status' in response.data['error']
        
        # Test deletion forbidden for open status
        open_ticket = TicketFactory(created_by=user, status='Open')
        url = reverse('tickets:ticket-detail', kwargs={'uuid': open_ticket.id})
        
        response = client.delete(url)
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_ai_severity_suggestion_endpoint_coverage(self, authenticated_associate):
        """Test complete AI severity suggestion endpoint functionality"""
        client, user = authenticated_associate
        url = reverse('tickets:ai-suggest-severity')
        
        # Test successful AI suggestion
        with patch('apps.ai_integration.services.ai_service.predict_severity') as mock_ai:
            mock_ai.return_value = 'Very High'
            
            data = {
                'title': 'Critical Production Outage',
                'description': 'Complete system failure affecting all users. Revenue impact significant.'
            }
            
            response = client.post(url, data, format='json')
            
            assert response.status_code == status.HTTP_200_OK
            assert response.data['suggested_severity'] == 'Very High'
            assert response.data['confidence'] == 0.85
            assert 'reasoning' in response.data
            assert 'Very High priority' in response.data['reasoning']

        # Test different severity levels
        test_cases = [
            ('Minor UI glitch', 'Easy'),
            ('Performance issue', 'Low'),
            ('Feature not working', 'Medium'),
            ('Security vulnerability', 'High'),
            ('System down', 'Very High')
        ]
        
        for description, expected_severity in test_cases:
            with patch('apps.ai_integration.services.ai_service.predict_severity') as mock_ai:
                mock_ai.return_value = expected_severity
                
                data = {
                    'title': f'Test {expected_severity} Issue',
                    'description': description
                }
                
                response = client.post(url, data, format='json')
                assert response.status_code == status.HTTP_200_OK
                assert response.data['suggested_severity'] == expected_severity

        # Test AI service error handling
        with patch('apps.ai_integration.services.ai_service.predict_severity') as mock_ai:
            mock_ai.side_effect = Exception('OpenAI API rate limit exceeded')
            
            data = {
                'title': 'Test Error Handling',
                'description': 'This should trigger an AI service error'
            }
            
            response = client.post(url, data, format='json')
            assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
            assert 'AI service error' in response.data['error']
            assert 'OpenAI API rate limit exceeded' in response.data['error']

        # Test validation errors
        invalid_requests = [
            {},  # Empty request
            {'title': 'Only title'},  # Missing description
            {'description': 'Only description'},  # Missing title
            {'title': '', 'description': 'Empty title'},  # Empty title
            {'title': 'Title', 'description': ''},  # Empty description
        ]
        
        for invalid_data in invalid_requests:
            response = client.post(url, invalid_data, format='json')
            assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_ticket_review_endpoint_coverage(self, authenticated_manager):
        """Test complete ticket review endpoint functionality"""
        client, manager = authenticated_manager
        
        # Create test data
        associate = AssociateUserFactory()
        draft_ticket = DraftTicketFactory(created_by=associate, severity='Medium')
        
        url = reverse('tickets:ticket-review', kwargs={'uuid': draft_ticket.id})
        
        # Test successful approval
        approval_data = {'action': 'approve'}
        response = client.post(url, approval_data, format='json')
        
        assert response.status_code == status.HTTP_200_OK
        
        # Verify ticket status change
        draft_ticket.refresh_from_db()
        assert draft_ticket.status == 'Pending'
        
        # Verify history creation
        history = TicketHistory.objects.filter(ticket=draft_ticket, action_type='approved').first()
        assert history is not None
        assert history.changed_by == manager

        # Test severity change with escalation
        draft_ticket2 = DraftTicketFactory(created_by=associate, severity='Low')
        url2 = reverse('tickets:ticket-review', kwargs={'uuid': draft_ticket2.id})
        
        escalation_data = {
            'action': 'change_severity',
            'severity': 'Very High',
            'severity_change_reason': 'Security implications discovered during review'
        }
        
        response = client.post(url2, escalation_data, format='json')
        assert response.status_code == status.HTTP_200_OK
        
        # Verify escalation to review status
        draft_ticket2.refresh_from_db()
        assert draft_ticket2.severity == 'Very High'
        assert draft_ticket2.status == 'Review'
        
        # Verify history with reason
        history = TicketHistory.objects.filter(
            ticket=draft_ticket2, 
            action_type='severity_changed'
        ).first()
        assert history is not None
        assert history.severity_change_reason == escalation_data['severity_change_reason']

        # Test severity change with approval
        draft_ticket3 = DraftTicketFactory(created_by=associate, severity='High')
        url3 = reverse('tickets:ticket-review', kwargs={'uuid': draft_ticket3.id})
        
        downgrade_data = {
            'action': 'change_severity',
            'severity': 'Medium',
            'severity_change_reason': 'Impact assessment shows lower priority'
        }
        
        response = client.post(url3, downgrade_data, format='json')
        assert response.status_code == status.HTTP_200_OK
        
        # Verify direct approval for downgrade
        draft_ticket3.refresh_from_db()
        assert draft_ticket3.severity == 'Medium'
        assert draft_ticket3.status == 'Pending'

        # Test error cases
        error_test_cases = [
            # Manager reviewing own ticket
            (DraftTicketFactory(created_by=manager), {'action': 'approve'}, 
             status.HTTP_403_FORBIDDEN, 'Cannot review your own ticket'),
            
            # Reviewing non-draft ticket
            (PendingTicketFactory(created_by=associate), {'action': 'approve'}, 
             status.HTTP_400_BAD_REQUEST, 'Only draft tickets can be reviewed'),
            
            # Invalid action
            (DraftTicketFactory(created_by=associate), {'action': 'invalid'}, 
             status.HTTP_400_BAD_REQUEST, 'Invalid action'),
            
            # Change severity without new severity
            (DraftTicketFactory(created_by=associate), 
             {'action': 'change_severity', 'severity_change_reason': 'test'}, 
             status.HTTP_400_BAD_REQUEST, 'severity and severity_change_reason are required'),
            
            # Change severity without reason
            (DraftTicketFactory(created_by=associate), 
             {'action': 'change_severity', 'severity': 'High'}, 
             status.HTTP_400_BAD_REQUEST, 'severity and severity_change_reason are required'),
        ]
        
        for test_ticket, test_data, expected_status, expected_error in error_test_cases:
            test_url = reverse('tickets:ticket-review', kwargs={'uuid': test_ticket.id})
            response = client.post(test_url, test_data, format='json')
            assert response.status_code == expected_status
            if expected_error:
                assert expected_error in response.data['error']

    def test_ticket_history_endpoint_coverage(self, authenticated_associate, authenticated_manager):
        """Test complete ticket history endpoint functionality"""
        associate_client, associate_user = authenticated_associate
        manager_client, manager_user = authenticated_manager
        
        # Create ticket with comprehensive history
        ticket = TicketFactory(created_by=associate_user)
        
        # Create various history entries
        history_entries = [
            TicketHistoryFactory(
                ticket=ticket, 
                action_type='created', 
                changed_by=associate_user,
                old_value=None,
                new_value='Draft'
            ),
            TicketHistoryFactory(
                ticket=ticket, 
                action_type='edited', 
                changed_by=associate_user,
                old_value='Original Title',
                new_value='Updated Title'
            ),
            TicketHistoryFactory(
                ticket=ticket, 
                action_type='severity_changed', 
                changed_by=manager_user,
                old_value='Medium',
                new_value='High',
                reason='Business impact assessment'
            ),
            TicketHistoryFactory(
                ticket=ticket, 
                action_type='status_changed', 
                changed_by=manager_user,
                old_value='Draft',
                new_value='Pending'
            ),
        ]
        
        url = reverse('tickets:ticket-history', kwargs={'uuid': ticket.id})
        
        # Test associate can see their ticket history
        response = associate_client.get(url)
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data['results']) == len(history_entries)
        
        # Verify history ordering (most recent first)
        results = response.data['results']
        timestamps = [entry['timestamp'] for entry in results]
        assert timestamps == sorted(timestamps, reverse=True)
        
        # Test manager can see any ticket history
        response = manager_client.get(url)
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data['results']) == len(history_entries)
        
        # Test associate cannot see other user's ticket history
        other_user = AssociateUserFactory()
        other_ticket = TicketFactory(created_by=other_user)
        TicketHistoryFactory(ticket=other_ticket)
        
        other_url = reverse('tickets:ticket-history', kwargs={'uuid': other_ticket.id})
        response = associate_client.get(other_url)
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data['results']) == 0  # No access to other user's history
        
        # Test history content structure
        history_item = results[0]
        required_fields = ['id', 'action_type', 'old_value', 'new_value', 'reason', 'changed_by', 'timestamp']
        for field in required_fields:
            assert field in history_item
        
        # Test pagination if many history entries
        # Create many more history entries
        for i in range(25):
            TicketHistoryFactory(ticket=ticket, action_type='edited')
        
        response = associate_client.get(url)
        assert response.status_code == status.HTTP_200_OK
        assert 'next' in response.data or 'previous' in response.data  # Pagination present
        assert response.data['count'] > 20  # Total count available

    def test_endpoint_authentication_and_permissions(self, unauthenticated_client):
        """Test authentication and permission requirements across all endpoints"""
        # Create test data
        user = AssociateUserFactory()
        ticket = TicketFactory(created_by=user)
        
        endpoints_to_test = [
            ('GET', reverse('tickets:ticket-list-create')),
            ('POST', reverse('tickets:ticket-list-create')),
            ('GET', reverse('tickets:ticket-detail', kwargs={'uuid': ticket.id})),
            ('PATCH', reverse('tickets:ticket-detail', kwargs={'uuid': ticket.id})),
            ('DELETE', reverse('tickets:ticket-detail', kwargs={'uuid': ticket.id})),
            ('POST', reverse('tickets:ai-suggest-severity')),
            ('POST', reverse('tickets:ticket-review', kwargs={'uuid': ticket.id})),
            ('GET', reverse('tickets:ticket-history', kwargs={'uuid': ticket.id})),
        ]
        
        # Test all endpoints require authentication
        for method, url in endpoints_to_test:
            if method == 'GET':
                response = unauthenticated_client.get(url)
            elif method == 'POST':
                response = unauthenticated_client.post(url, {})
            elif method == 'PATCH':
                response = unauthenticated_client.patch(url, {})
            elif method == 'DELETE':
                response = unauthenticated_client.delete(url)
            
            assert response.status_code == status.HTTP_401_UNAUTHORIZED, f"Endpoint {method} {url} should require authentication"

    def test_endpoint_error_handling(self, authenticated_associate):
        """Test error handling across all endpoints"""
        client, user = authenticated_associate
        
        # Test 404 errors with invalid UUIDs
        invalid_uuid = '12345678-1234-5678-9012-123456789012'
        
        endpoints_404 = [
            ('GET', reverse('tickets:ticket-detail', kwargs={'uuid': invalid_uuid})),
            ('PATCH', reverse('tickets:ticket-detail', kwargs={'uuid': invalid_uuid})),
            ('DELETE', reverse('tickets:ticket-detail', kwargs={'uuid': invalid_uuid})),
            ('POST', reverse('tickets:ticket-review', kwargs={'uuid': invalid_uuid})),
            ('GET', reverse('tickets:ticket-history', kwargs={'uuid': invalid_uuid})),
        ]
        
        for method, url in endpoints_404:
            if method == 'GET':
                response = client.get(url)
            elif method == 'POST':
                response = client.post(url, {'action': 'approve'})
            elif method == 'PATCH':
                response = client.patch(url, {'title': 'test'})
            elif method == 'DELETE':
                response = client.delete(url)
            
            assert response.status_code == status.HTTP_404_NOT_FOUND, f"Endpoint {method} {url} should return 404 for invalid UUID"
        
        # Test malformed UUID
        malformed_uuid = 'not-a-uuid'
        detail_url = f"/api/tickets/{malformed_uuid}/"
        
        response = client.get(detail_url)
        # Should return 404 or 400 depending on URL routing
        assert response.status_code in [status.HTTP_404_NOT_FOUND, status.HTTP_400_BAD_REQUEST] 