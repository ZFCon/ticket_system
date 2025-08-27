"""
Tests for CSV processing services.
"""

import pytest
from django.test import TestCase
from django.contrib.auth import get_user_model
from apps.tickets.models import Ticket
from apps.users.models import User as UserModel
from apps.csv_processor.services import (
    CSVExportService, CSVProcessorService, CSVImportService, CSVWorkflowService
)
from tablib import Dataset
from datetime import date, timedelta

User = get_user_model()


class CSVExportServiceTest(TestCase):
    """Test CSV export functionality."""
    
    def setUp(self):
        """Set up test data."""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            role=UserModel.ROLE_ASSOCIATE
        )
        
        # Create test tickets
        self.pending_ticket1 = Ticket.objects.create(
            title='Test Ticket 1',
            description='Test description 1',
            severity=Ticket.SEVERITY_MEDIUM,
            status=Ticket.STATUS_PENDING,
            due_date=date.today() + timedelta(days=7),
            created_by=self.user
        )
        
        self.pending_ticket2 = Ticket.objects.create(
            title='Test Ticket 2',
            description='Test description 2',
            severity=Ticket.SEVERITY_HIGH,
            status=Ticket.STATUS_PENDING,
            due_date=date.today() + timedelta(days=3),
            created_by=self.user
        )
        
        # Create non-pending ticket (should not be exported)
        self.draft_ticket = Ticket.objects.create(
            title='Draft Ticket',
            description='Draft description',
            severity=Ticket.SEVERITY_LOW,
            status=Ticket.STATUS_DRAFT,
            due_date=date.today() + timedelta(days=10),
            created_by=self.user
        )
    
    def test_export_pending_tickets_to_string(self):
        """Test exporting pending tickets to CSV string."""
        csv_content = CSVExportService.export_pending_tickets_to_string()
        
        # Parse CSV to verify content
        dataset = Dataset()
        dataset.csv = csv_content
        
        # Should have 2 pending tickets
        self.assertEqual(len(dataset), 2)
        
        # Check headers
        expected_headers = [
            'ticket_id', 'ticket_number', 'title', 'description',
            'severity', 'status', 'due_date', 'created_by', 'created_at'
        ]
        self.assertEqual(list(dataset.headers), expected_headers)
        
        # Check that only pending tickets are included
        statuses = [row[dataset.headers.index('status')] for row in dataset]
        self.assertTrue(all(status == Ticket.STATUS_PENDING for status in statuses))
    
    def test_export_pending_tickets_http_response(self):
        """Test exporting pending tickets as HTTP response."""
        response = CSVExportService.export_pending_tickets()
        
        self.assertEqual(response['Content-Type'], 'text/csv')
        self.assertIn('attachment', response['Content-Disposition'])
        self.assertIn('pending_tickets_', response['Content-Disposition'])
    
    def test_export_no_pending_tickets(self):
        """Test export when no pending tickets exist."""
        # Change all tickets to non-pending status
        Ticket.objects.filter(status=Ticket.STATUS_PENDING).update(status=Ticket.STATUS_DRAFT)
        
        csv_content = CSVExportService.export_pending_tickets_to_string()
        dataset = Dataset()
        dataset.csv = csv_content
        
        # Should have only headers, no data rows
        self.assertEqual(len(dataset), 0)


class CSVProcessorServiceTest(TestCase):
    """Test CSV processing functionality."""
    
    def test_process_csv_content(self):
        """Test processing CSV content with status updates."""
        # Create sample CSV content
        original_csv = (
            "ticket_id,ticket_number,title,description,severity,status,due_date,created_by,created_at\n"
            "1,TKT-2025-000001,Test 1,Desc 1,medium,pending,2025-01-01,user1,2025-01-01T00:00:00\n"
            "2,TKT-2025-000002,Test 2,Desc 2,high,pending,2025-01-02,user2,2025-01-02T00:00:00\n"
            "3,TKT-2025-000003,Test 3,Desc 3,low,pending,2025-01-03,user3,2025-01-03T00:00:00\n"
            "4,TKT-2025-000004,Test 4,Desc 4,medium,pending,2025-01-04,user4,2025-01-04T00:00:00\n"
            "5,TKT-2025-000005,Test 5,Desc 5,high,pending,2025-01-05,user5,2025-01-05T00:00:00\n"
            "6,TKT-2025-000006,Test 6,Desc 6,low,pending,2025-01-06,user6,2025-01-06T00:00:00\n"
            "7,TKT-2025-000007,Test 7,Desc 7,medium,pending,2025-01-07,user7,2025-01-07T00:00:00\n"
            "8,TKT-2025-000008,Test 8,Desc 8,high,pending,2025-01-08,user8,2025-01-08T00:00:00\n"
            "9,TKT-2025-000009,Test 9,Desc 9,low,pending,2025-01-09,user9,2025-01-09T00:00:00\n"
            "10,TKT-2025-000010,Test 10,Desc 10,medium,pending,2025-01-10,user10,2025-01-10T00:00:00\n"
        )
        
        processed_csv = CSVProcessorService.process_csv_content(original_csv)
        
        # Parse processed CSV
        dataset = Dataset()
        dataset.csv = processed_csv
        
        # Should have same number of rows
        self.assertEqual(len(dataset), 10)
        
        # Count status distribution
        status_index = dataset.headers.index('status')
        statuses = [row[status_index] for row in dataset]
        
        pending_count = statuses.count('pending')
        open_count = statuses.count('open')
        closed_count = statuses.count('closed')
        
        # Should have roughly 30% distribution (allowing for rounding)
        self.assertGreaterEqual(pending_count, 2)
        self.assertGreaterEqual(open_count, 2)
        self.assertGreaterEqual(closed_count, 2)
        self.assertEqual(pending_count + open_count + closed_count, 10)
    
    def test_process_empty_csv(self):
        """Test processing empty CSV."""
        empty_csv = "ticket_id,status\n"
        
        processed_csv = CSVProcessorService.process_csv_content(empty_csv)
        
        # Should return the same empty CSV
        self.assertEqual(processed_csv, empty_csv)
    
    def test_process_csv_without_status_column(self):
        """Test processing CSV without status column."""
        csv_without_status = (
            "ticket_id,title,description\n"
            "1,Test 1,Desc 1\n"
            "2,Test 2,Desc 2\n"
        )
        
        processed_csv = CSVProcessorService.process_csv_content(csv_without_status)
        
        # Should return original CSV unchanged
        self.assertEqual(processed_csv, csv_without_status)


class CSVImportServiceTest(TestCase):
    """Test CSV import functionality."""
    
    def setUp(self):
        """Set up test data."""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            role='Associate'
        )
        
        # Create test tickets
        self.ticket1 = Ticket.objects.create(
            title='Test Ticket 1',
            description='Test description 1',
            severity='medium',
            status='pending',
            due_date=date.today() + timedelta(days=7),
            created_by=self.user
        )
        
        self.ticket2 = Ticket.objects.create(
            title='Test Ticket 2',
            description='Test description 2',
            severity='high',
            status='pending',
            due_date=date.today() + timedelta(days=3),
            created_by=self.user
        )
    
    def test_import_csv_content(self):
        """Test importing CSV content and updating ticket statuses."""
        # Create CSV with status updates
        csv_content = f"""ticket_id,status
{self.ticket1.id},open
{self.ticket2.id},closed"""
        
        results = CSVImportService.import_csv_content(csv_content)
        
        # Check results
        self.assertEqual(results['total_processed'], 2)
        self.assertEqual(results['updated_tickets'], 2)
        self.assertEqual(len(results['errors']), 0)
        self.assertEqual(results['status_counts']['open'], 1)
        self.assertEqual(results['status_counts']['closed'], 1)
        
        # Verify tickets were updated
        self.ticket1.refresh_from_db()
        self.ticket2.refresh_from_db()
        
        self.assertEqual(self.ticket1.status, 'open')
        self.assertEqual(self.ticket2.status, 'closed')
    
    def test_import_csv_with_nonexistent_ticket(self):
        """Test importing CSV with non-existent ticket ID."""
        csv_content = """ticket_id,status
99999999-9999-9999-9999-999999999999,open"""
        
        results = CSVImportService.import_csv_content(csv_content)
        
        # Should have errors for non-existent ticket
        self.assertEqual(results['total_processed'], 1)
        self.assertEqual(results['updated_tickets'], 0)
        self.assertGreater(len(results['errors']), 0)


class CSVWorkflowServiceTest(TestCase):
    """Test complete CSV workflow."""
    
    def setUp(self):
        """Set up test data."""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            role='Associate'
        )
        
        # Create pending tickets
        for i in range(5):
            Ticket.objects.create(
                title=f'Test Ticket {i+1}',
                description=f'Test description {i+1}',
                severity='medium',
                status='pending',
                due_date=date.today() + timedelta(days=7),
                created_by=self.user
            )
    
    def test_run_complete_workflow(self):
        """Test running the complete CSV workflow."""
        results = CSVWorkflowService.run_complete_workflow()
        
        # Check workflow results
        self.assertTrue(results['export_success'])
        self.assertTrue(results['process_success'])
        self.assertTrue(results['import_success'])
        self.assertEqual(results['export_count'], 5)
        self.assertEqual(len(results['errors']), 0)
        
        # Verify some tickets have been updated
        updated_tickets = Ticket.objects.exclude(status='pending').count()
        self.assertGreater(updated_tickets, 0)
    
    def test_get_workflow_summary(self):
        """Test getting workflow summary."""
        summary = CSVWorkflowService.get_workflow_summary()
        
        # Check summary structure
        expected_keys = ['total_tickets', 'draft', 'review', 'pending', 'open', 'closed']
        for key in expected_keys:
            self.assertIn(key, summary)
        
        # Check that pending count matches our test data
        self.assertEqual(summary['pending'], 5)
        self.assertEqual(summary['total_tickets'], 5)
    
    def test_workflow_with_no_pending_tickets(self):
        """Test workflow when no pending tickets exist."""
        # Change all tickets to draft status
        Ticket.objects.update(status='draft')
        
        results = CSVWorkflowService.run_complete_workflow()
        
        # Should succeed but with no tickets to process
        self.assertTrue(results['export_success'])
        self.assertEqual(results['export_count'], 0)
        self.assertIn('No pending tickets to process', results['errors'])
