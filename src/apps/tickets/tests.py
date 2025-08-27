"""
Test cases for tickets app - simplified version for Django test runner.
"""

from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
# from rest_framework.authtoken.models import Token
from datetime import date, timedelta
from unittest.mock import patch

from .models import Ticket, TicketHistory
from ..users.models import User as UserModel

User = get_user_model()


class TicketTestCase(TestCase):
    """Base test case with common setup for ticket tests"""
    
    def setUp(self):
        """Set up test data"""
        # Create test users
        self.associate_user = User.objects.create_user(
            username='associate_test',
            email='associate@test.com',
            password='testpass123',
            role=UserModel.ROLE_ASSOCIATE
        )
        
        self.manager_user = User.objects.create_user(
            username='manager_test',
            email='manager@test.com',
            password='testpass123',
            role=UserModel.ROLE_MANAGER
        )
        
        # Create API clients
        self.client = APIClient()
        self.associate_client = APIClient()
        self.manager_client = APIClient()
        
        # Set up authenticated clients using force_authenticate
        self.associate_client.force_authenticate(user=self.associate_user)
        self.manager_client.force_authenticate(user=self.manager_user)
        
        # Create test tickets
        self.test_ticket = Ticket.objects.create(
            title='Test Ticket',
            description='Test description',
            severity=Ticket.SEVERITY_MEDIUM,
            status=Ticket.STATUS_DRAFT,
            due_date=date.today() + timedelta(days=7),
            created_by=self.associate_user
        )


class TicketListCreateViewTest(TicketTestCase):
    """Test cases for TicketListCreateView"""
    
    def test_list_tickets_unauthenticated(self):
        """Test that unauthenticated users cannot access ticket list"""
        url = reverse('tickets:ticket-list-create')
        response = self.client.get(url)
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])
    
    def test_list_tickets_associate_sees_own_only(self):
        """Test that associates only see their own tickets"""
        # Clear existing tickets and create fresh ones
        Ticket.objects.all().delete()
        
        # Create our test ticket
        own_ticket = Ticket.objects.create(
            title='Own Ticket',
            description='Own description',
            severity=Ticket.SEVERITY_MEDIUM,
            status=Ticket.STATUS_DRAFT,
            due_date=date.today() + timedelta(days=7),
            created_by=self.associate_user
        )
        
        # Create another user's ticket
        other_user = User.objects.create_user(
            username='other_user',
            email='other@test.com',
            password='testpass123',
            role=UserModel.ROLE_ASSOCIATE
        )
        Ticket.objects.create(
            title='Other User Ticket',
            description='Other description',
            severity=Ticket.SEVERITY_HIGH,
            status=Ticket.STATUS_DRAFT,
            due_date=date.today() + timedelta(days=5),
            created_by=other_user
        )
        
        url = reverse('tickets:ticket-list-create')
        response = self.associate_client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['id'], str(own_ticket.id))
    
    def test_list_tickets_manager_sees_all(self):
        """Test that managers see all tickets"""
        # Clear existing tickets
        Ticket.objects.all().delete()
        
        # Create tickets by different users
        user1 = User.objects.create_user(
            username='user1',
            email='user1@test.com',
            password='testpass123',
            role=UserModel.ROLE_ASSOCIATE
        )
        user2 = User.objects.create_user(
            username='user2',
            email='user2@test.com',
            password='testpass123',
            role=UserModel.ROLE_ASSOCIATE
        )
        
        Ticket.objects.create(
            title='Ticket 1',
            description='Description 1',
            severity=Ticket.SEVERITY_MEDIUM,
            status=Ticket.STATUS_DRAFT,
            due_date=date.today() + timedelta(days=7),
            created_by=user1
        )
        Ticket.objects.create(
            title='Ticket 2',
            description='Description 2',
            severity=Ticket.SEVERITY_LOW,
            status=Ticket.STATUS_DRAFT,
            due_date=date.today() + timedelta(days=3),
            created_by=user2
        )
        
        url = reverse('tickets:ticket-list-create')
        response = self.manager_client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 2)
    
    def test_list_tickets_with_filters(self):
        """Test ticket filtering functionality"""
        # Create tickets with different attributes
        Ticket.objects.create(
            title='High Priority Ticket',
            description='High priority description',
            severity=Ticket.SEVERITY_HIGH,
            status=Ticket.STATUS_PENDING,
            due_date=date.today() + timedelta(days=1),
            created_by=self.associate_user
        )
        
        url = reverse('tickets:ticket-list-create')
        
        # Test severity filter
        response = self.manager_client.get(url, {'severity': Ticket.SEVERITY_HIGH})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['severity'], Ticket.SEVERITY_HIGH)
        
        # Test status filter
        response = self.manager_client.get(url, {'status': Ticket.STATUS_DRAFT})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['status'], Ticket.STATUS_DRAFT)
    
    @patch('apps.ai_integration.services.ai_service.predict_severity')
    def test_create_ticket_success(self, mock_predict):
        """Test successful ticket creation"""
        mock_predict.return_value = 'High'
        
        url = reverse('tickets:ticket-list-create')
        data = {
            'title': 'New Test Ticket',
            'description': 'New test description',
            'severity': Ticket.SEVERITY_MEDIUM,
            'due_date': (date.today() + timedelta(days=10)).isoformat()
        }
        
        response = self.associate_client.post(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['title'], 'New Test Ticket')
        self.assertEqual(response.data['ai_suggested_severity'], 'High')
        
        # Verify ticket was created in database
        # The response might not contain 'id' field, so let's find the ticket by title
        ticket = Ticket.objects.get(title='New Test Ticket', created_by=self.associate_user)
        self.assertEqual(ticket.created_by, self.associate_user)
        self.assertEqual(ticket.status, Ticket.STATUS_DRAFT)
    
    def test_create_ticket_unauthenticated(self):
        """Test ticket creation without authentication"""
        url = reverse('tickets:ticket-list-create')
        data = {
            'title': 'Test ticket',
            'description': 'Test description',
            'severity': Ticket.SEVERITY_MEDIUM,
            'due_date': (date.today() + timedelta(days=7)).isoformat()
        }
        
        response = self.client.post(url, data, format='json')
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])
    
    def test_create_ticket_invalid_data(self):
        """Test ticket creation with invalid data"""
        url = reverse('tickets:ticket-list-create')
        data = {
            'title': '',  # Required field empty
            'description': 'Test description',
            'severity': 'InvalidSeverity',  # Invalid choice
        }
        
        response = self.associate_client.post(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class TicketDetailViewTest(TicketTestCase):
    """Test cases for TicketDetailView"""
    
    def test_get_ticket_detail_success(self):
        """Test successful ticket detail retrieval"""
        url = reverse('tickets:ticket-detail', kwargs={'id': self.test_ticket.id})
        response = self.associate_client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], str(self.test_ticket.id))
        self.assertEqual(response.data['title'], self.test_ticket.title)
    
    def test_get_ticket_detail_not_found(self):
        """Test ticket detail with non-existent UUID"""
        url = reverse('tickets:ticket-detail', kwargs={'id': '12345678-1234-5678-9012-123456789012'})
        response = self.associate_client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
    
    def test_update_ticket_success(self):
        """Test successful ticket update"""
        url = reverse('tickets:ticket-detail', kwargs={'id': self.test_ticket.id})
        data = {
            'title': 'Updated title',
            'description': 'Updated description',
            'due_date': (date.today() + timedelta(days=14)).isoformat()
        }
        
        response = self.associate_client.patch(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['title'], 'Updated title')
        
        # Verify in database
        self.test_ticket.refresh_from_db()
        self.assertEqual(self.test_ticket.title, 'Updated title')
    
    def test_delete_ticket_success(self):
        """Test successful ticket soft deletion"""
        url = reverse('tickets:ticket-detail', kwargs={'id': self.test_ticket.id})
        response = self.associate_client.delete(url)
        
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        
        # Verify soft delete
        self.test_ticket.refresh_from_db()
        self.assertTrue(self.test_ticket.is_deleted)


class SeveritySuggestionViewTest(TicketTestCase):
    """Test cases for SeveritySuggestionView"""
    
    @patch('apps.ai_integration.services.ai_service.predict_severity')
    def test_severity_suggestion_success(self, mock_predict):
        """Test successful AI severity suggestion"""
        mock_predict.return_value = 'High'
        
        url = reverse('tickets:ai-suggest-severity')
        data = {
            'title': 'Critical system failure',
            'description': 'The entire system is down and users cannot access the application'
        }
        
        response = self.associate_client.post(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['suggested_severity'], 'High')
        self.assertIn('confidence', response.data)
        self.assertIn('reasoning', response.data)
    
    @patch('apps.ai_integration.services.ai_service.predict_severity')
    def test_severity_suggestion_ai_error(self, mock_predict):
        """Test AI service error handling"""
        mock_predict.side_effect = Exception('AI service unavailable')
        
        url = reverse('tickets:ai-suggest-severity')
        data = {
            'title': 'Test ticket',
            'description': 'Test description'
        }
        
        response = self.associate_client.post(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertIn('AI service error', response.data['error'])
    
    def test_severity_suggestion_unauthenticated(self):
        """Test severity suggestion without authentication"""
        url = reverse('tickets:ai-suggest-severity')
        data = {
            'title': 'Test ticket',
            'description': 'Test description'
        }
        
        response = self.client.post(url, data, format='json')
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])


class TicketModelTest(TestCase):
    """Test cases for Ticket model methods"""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='test_user',
            email='test@test.com',
            password='testpass123',
            role=UserModel.ROLE_ASSOCIATE
        )
    
    def test_ticket_number_generation(self):
        """Test automatic ticket number generation"""
        ticket = Ticket.objects.create(
            title='Test Ticket',
            description='Test description',
            severity=Ticket.SEVERITY_MEDIUM,
            due_date=date.today() + timedelta(days=7),
            created_by=self.user
        )
        
        current_year = date.today().year
        self.assertTrue(ticket.ticket_number.startswith(f'TKT-{current_year}-'))
        # TKT-YYYY-XXXXXX format, where XXXXXX is 6 digits, so total length is 4+1+4+1+6 = 16 characters minimum
        self.assertGreaterEqual(len(ticket.ticket_number), 15)
        self.assertLessEqual(len(ticket.ticket_number), 17)
    
    def test_soft_delete_method(self):
        """Test soft delete functionality"""
        ticket = Ticket.objects.create(
            title='Test Ticket',
            description='Test description',
            severity=Ticket.SEVERITY_MEDIUM,
            status=Ticket.STATUS_DRAFT,
            due_date=date.today() + timedelta(days=7),
            created_by=self.user
        )
        
        ticket.soft_delete()
        
        self.assertTrue(ticket.is_deleted)
        # Ticket should not appear in default queryset
        self.assertNotIn(ticket, Ticket.objects.all())
        # But should appear in with_deleted queryset
        self.assertIn(ticket, Ticket.objects.with_deleted())
    
    def test_can_be_reviewed_by(self):
        """Test ticket review permission logic"""
        associate = User.objects.create_user(
            username='associate_user',
            email='associate@test.com',
            password='testpass123',
            role=UserModel.ROLE_ASSOCIATE
        )
        manager = User.objects.create_user(
            username='manager_user',
            email='manager@test.com',
            password='testpass123',
            role=UserModel.ROLE_MANAGER
        )
        
        ticket = Ticket.objects.create(
            title='Test Ticket',
            description='Test description',
            severity=Ticket.SEVERITY_MEDIUM,
            status=Ticket.STATUS_DRAFT,
            due_date=date.today() + timedelta(days=7),
            created_by=associate
        )
        
        # Manager can review associate's draft ticket
        self.assertTrue(ticket.can_be_reviewed_by(manager))
        
        # Associate cannot review their own ticket
        self.assertFalse(ticket.can_be_reviewed_by(associate))
        
        # Cannot review non-draft tickets
        ticket.status = Ticket.STATUS_PENDING
        self.assertFalse(ticket.can_be_reviewed_by(manager))


class TicketHistoryViewTest(TicketTestCase):
    """Test cases for TicketHistoryView"""
    
    def setUp(self):
        """Set up additional test data for history tests"""
        super().setUp()
        
        # Create a ticket with some history
        self.history_ticket = Ticket.objects.create(
            title='History Test Ticket',
            description='Test description for history',
            severity=Ticket.SEVERITY_HIGH,
            status=Ticket.STATUS_DRAFT,
            due_date=date.today() + timedelta(days=5),
            created_by=self.associate_user
        )
        
        # Create some history entries
        self.history_entry_1 = TicketHistory.objects.create(
            ticket=self.history_ticket,
            action_type=TicketHistory.ACTION_CREATED,
            new_value='Created ticket',
            changed_by=self.associate_user
        )
        
        self.history_entry_2 = TicketHistory.objects.create(
            ticket=self.history_ticket,
            action_type=TicketHistory.ACTION_SEVERITY_CHANGED,
            old_value=Ticket.SEVERITY_MEDIUM,
            new_value=Ticket.SEVERITY_HIGH,
            reason='Escalated due to business impact',
            changed_by=self.manager_user
        )
        
        self.history_entry_3 = TicketHistory.objects.create(
            ticket=self.history_ticket,
            action_type=TicketHistory.ACTION_STATUS_CHANGED,
            old_value=Ticket.STATUS_DRAFT,
            new_value=Ticket.STATUS_REVIEW,
            changed_by=self.manager_user
        )
    
    def test_get_ticket_history_success_as_creator(self):
        """Test that ticket creator can view history of their own ticket"""
        url = reverse('tickets:ticket-history', kwargs={'id': self.history_ticket.id})
        response = self.associate_client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 3)
        
        # Verify ordering (most recent first)
        results = response.data['results']
        self.assertEqual(results[0]['action_type'], TicketHistory.ACTION_STATUS_CHANGED)
        self.assertEqual(results[1]['action_type'], TicketHistory.ACTION_SEVERITY_CHANGED)
        self.assertEqual(results[2]['action_type'], TicketHistory.ACTION_CREATED)
        
        # Verify content
        self.assertEqual(results[1]['old_value'], Ticket.SEVERITY_MEDIUM)
        self.assertEqual(results[1]['new_value'], Ticket.SEVERITY_HIGH)
        self.assertEqual(results[1]['reason'], 'Escalated due to business impact')
    
    def test_get_ticket_history_success_as_manager(self):
        """Test that managers can view history of any ticket"""
        url = reverse('tickets:ticket-history', kwargs={'id': self.history_ticket.id})
        response = self.manager_client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 3)
    
    def test_get_ticket_history_forbidden_for_other_associate(self):
        """Test that associates cannot view history of other users' tickets"""
        # Create another associate user
        other_associate = User.objects.create_user(
            username='other_associate',
            email='other@test.com',
            password='testpass123',
            role=UserModel.ROLE_ASSOCIATE
        )
        other_client = APIClient()
        other_client.force_authenticate(user=other_associate)
        
        url = reverse('tickets:ticket-history', kwargs={'id': self.history_ticket.id})
        response = other_client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Should return empty results for other associate's ticket
        self.assertEqual(len(response.data['results']), 0)
    
    def test_get_ticket_history_unauthenticated(self):
        """Test that unauthenticated users cannot access ticket history"""
        url = reverse('tickets:ticket-history', kwargs={'id': self.history_ticket.id})
        response = self.client.get(url)
        
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])
    
    def test_get_ticket_history_nonexistent_ticket(self):
        """Test history request for non-existent ticket"""
        url = reverse('tickets:ticket-history', kwargs={'id': '12345678-1234-5678-9012-123456789012'})
        response = self.associate_client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
    
    def test_get_ticket_history_empty(self):
        """Test history for ticket with no history entries"""
        # Create a ticket with no history
        empty_ticket = Ticket.objects.create(
            title='Empty History Ticket',
            description='No history yet',
            severity=Ticket.SEVERITY_LOW,
            status=Ticket.STATUS_DRAFT,
            due_date=date.today() + timedelta(days=3),
            created_by=self.associate_user
        )
        
        # Delete any auto-created history entries if they exist
        TicketHistory.objects.filter(ticket=empty_ticket).delete()
        
        url = reverse('tickets:ticket-history', kwargs={'id': empty_ticket.id})
        response = self.associate_client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 0)
    
    def test_ticket_history_serializer_fields(self):
        """Test that all expected fields are present in history response"""
        url = reverse('tickets:ticket-history', kwargs={'id': self.history_ticket.id})
        response = self.associate_client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Check first history entry has all expected fields
        history_entry = response.data['results'][0]
        expected_fields = ['id', 'action_type', 'old_value', 'new_value', 'reason', 'changed_by', 'timestamp']
        
        for field in expected_fields:
            self.assertIn(field, history_entry)
        
        # Verify changed_by contains user string representation
        self.assertIsInstance(history_entry['changed_by'], str)
        self.assertIn('manager_test', history_entry['changed_by'])
        
        # Verify timestamp format
        self.assertIsNotNone(history_entry['timestamp'])
    
    def test_ticket_history_pagination(self):
        """Test pagination of ticket history"""
        # Create many history entries
        for i in range(15):
            TicketHistory.objects.create(
                ticket=self.history_ticket,
                action_type=TicketHistory.ACTION_EDITED,
                old_value=f'Old value {i}',
                new_value=f'New value {i}',
                changed_by=self.associate_user
            )
        
        url = reverse('tickets:ticket-history', kwargs={'id': self.history_ticket.id})
        response = self.associate_client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Check pagination fields
        self.assertIn('count', response.data)
        self.assertIn('next', response.data)
        self.assertIn('previous', response.data)
        self.assertIn('results', response.data)
        
        # Should have 18 total entries (3 from setUp + 15 new ones)
        self.assertEqual(response.data['count'], 18)
        
        # Default page size should limit results
        self.assertLessEqual(len(response.data['results']), 20)  # Assuming default page size is 20 or less


class TicketReviewViewTest(TicketTestCase):
    """Test cases for TicketReviewView"""
    
    def test_review_ticket_approve_success(self):
        """Test successful ticket approval by manager"""
        # Ensure ticket is in draft status
        self.test_ticket.status = Ticket.STATUS_DRAFT
        self.test_ticket.save()
        
        url = reverse('tickets:ticket-review', kwargs={'id': self.test_ticket.id})
        data = {'action': 'approve'}
        
        response = self.manager_client.post(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('message', response.data)
        
        # Verify ticket status changed
        self.test_ticket.refresh_from_db()
        self.assertEqual(self.test_ticket.status, Ticket.STATUS_PENDING)
    
    def test_review_ticket_change_severity_success(self):
        """Test successful severity change by manager"""
        self.test_ticket.status = Ticket.STATUS_DRAFT
        self.test_ticket.severity = Ticket.SEVERITY_MEDIUM
        self.test_ticket.save()
        
        url = reverse('tickets:ticket-review', kwargs={'id': self.test_ticket.id})
        data = {
            'action': 'change_severity',
            'new_severity': Ticket.SEVERITY_HIGH,
            'reason': 'Business critical issue'
        }
        
        response = self.manager_client.post(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Verify ticket severity and status changed
        self.test_ticket.refresh_from_db()
        self.assertEqual(self.test_ticket.severity, Ticket.SEVERITY_HIGH)
        self.assertEqual(self.test_ticket.status, Ticket.STATUS_REVIEW)  # Should go to review for severity increase
    
    def test_review_own_ticket_forbidden(self):
        """Test that managers cannot review their own tickets"""
        # Create ticket by manager
        manager_ticket = Ticket.objects.create(
            title='Manager Ticket',
            description='Created by manager',
            severity=Ticket.SEVERITY_MEDIUM,
            status=Ticket.STATUS_DRAFT,
            due_date=date.today() + timedelta(days=7),
            created_by=self.manager_user
        )
        
        url = reverse('tickets:ticket-review', kwargs={'id': manager_ticket.id})
        data = {'action': 'approve'}
        
        response = self.manager_client.post(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn('Cannot review your own ticket', response.data['error'])
    
    def test_review_non_draft_ticket_forbidden(self):
        """Test that only draft tickets can be reviewed"""
        self.test_ticket.status = Ticket.STATUS_PENDING
        self.test_ticket.save()
        
        url = reverse('tickets:ticket-review', kwargs={'id': self.test_ticket.id})
        data = {'action': 'approve'}
        
        response = self.manager_client.post(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('Only draft tickets can be reviewed', response.data['error'])
    
    def test_review_ticket_associate_forbidden(self):
        """Test that associates cannot review tickets"""
        url = reverse('tickets:ticket-review', kwargs={'id': self.test_ticket.id})
        data = {'action': 'approve'}
        
        response = self.associate_client.post(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
    
    def test_review_ticket_unauthenticated(self):
        """Test that unauthenticated users cannot review tickets"""
        url = reverse('tickets:ticket-review', kwargs={'id': self.test_ticket.id})
        data = {'action': 'approve'}
        
        response = self.client.post(url, data, format='json')
        
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])
    
    def test_review_nonexistent_ticket(self):
        """Test review of non-existent ticket"""
        url = reverse('tickets:ticket-review', kwargs={'id': '12345678-1234-5678-9012-123456789012'})
        data = {'action': 'approve'}
        
        response = self.manager_client.post(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
