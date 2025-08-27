"""
Tests for CSV processor API views.
"""

import pytest
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient
from rest_framework import status
from apps.tickets.models import Ticket
from datetime import date, timedelta
import io

User = get_user_model()


class CSVProcessorViewsTest(TestCase):
    """Test CSV processor API views."""
    
    def setUp(self):
        """Set up test data."""
        self.client = APIClient()
        
        # Create test users
        self.associate = User.objects.create_user(
            username='associate',
            email='associate@example.com',
            password='testpass123',
            role='Associate'
        )
        
        self.manager = User.objects.create_user(
            username='manager',
            email='manager@example.com',
            password='testpass123',
            role='Manager'
        )
        
        # Create test tickets
        for i in range(3):
            Ticket.objects.create(
                title=f'Test Ticket {i+1}',
                description=f'Test description {i+1}',
                severity='medium',
                status='pending',
                due_date=date.today() + timedelta(days=7),
                created_by=self.associate
            )


class CSVExportViewTest(CSVProcessorViewsTest):
    """Test CSV export view."""
    
    def test_export_as_manager(self):
        """Test CSV export as manager (should succeed)."""
        self.client.force_authenticate(user=self.manager)
        
        url = reverse('csv_processor:csv-export')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'text/csv')
        self.assertIn('attachment', response['Content-Disposition'])
    
    def test_export_as_associate(self):
        """Test CSV export as associate (should fail)."""
        self.client.force_authenticate(user=self.associate)
        
        url = reverse('csv_processor:csv-export')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
    
    def test_export_unauthenticated(self):
        """Test CSV export without authentication (should fail)."""
        url = reverse('csv_processor:csv-export')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_export_content(self):
        """Test CSV export content."""
        self.client.force_authenticate(user=self.manager)
        
        url = reverse('csv_processor:csv-export')
        response = self.client.get(url)
        
        # Check that response contains CSV data
        content = response.content.decode('utf-8')
        lines = content.strip().split('\n')
        
        # Should have header + 3 data rows
        self.assertEqual(len(lines), 4)
        
        # Check header
        header = lines[0]
        expected_columns = [
            'ticket_id', 'ticket_number', 'title', 'description',
            'severity', 'status', 'due_date', 'created_by', 'created_at'
        ]
        for column in expected_columns:
            self.assertIn(column, header)


class CSVImportViewTest(CSVProcessorViewsTest):
    """Test CSV import view."""
    
    def test_import_as_manager(self):
        """Test CSV import as manager (should succeed)."""
        self.client.force_authenticate(user=self.manager)
        
        # Get a ticket to update
        ticket = Ticket.objects.first()
        
        # Create CSV content
        csv_content = f"ticket_id,status\n{ticket.id},open"
        csv_file = SimpleUploadedFile(
            "test.csv",
            csv_content.encode('utf-8'),
            content_type="text/csv"
        )
        
        url = reverse('csv_processor:csv-import')
        response = self.client.post(url, {'csv_file': csv_file}, format='multipart')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('message', response.data)
        self.assertIn('results', response.data)
        
        # Verify ticket was updated
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, 'open')
    
    def test_import_as_associate(self):
        """Test CSV import as associate (should fail)."""
        self.client.force_authenticate(user=self.associate)
        
        csv_content = "ticket_id,status\n1,open"
        csv_file = SimpleUploadedFile(
            "test.csv",
            csv_content.encode('utf-8'),
            content_type="text/csv"
        )
        
        url = reverse('csv_processor:csv-import')
        response = self.client.post(url, {'csv_file': csv_file}, format='multipart')
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
    
    def test_import_without_file(self):
        """Test CSV import without file (should fail)."""
        self.client.force_authenticate(user=self.manager)
        
        url = reverse('csv_processor:csv-import')
        response = self.client.post(url, {})
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('No CSV file provided', response.data['error'])
    
    def test_import_non_csv_file(self):
        """Test CSV import with non-CSV file (should fail)."""
        self.client.force_authenticate(user=self.manager)
        
        txt_file = SimpleUploadedFile(
            "test.txt",
            b"not a csv file",
            content_type="text/plain"
        )
        
        url = reverse('csv_processor:csv-import')
        response = self.client.post(url, {'csv_file': txt_file}, format='multipart')
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('File must be a CSV file', response.data['error'])
    
    def test_import_invalid_encoding(self):
        """Test CSV import with invalid encoding (should fail)."""
        self.client.force_authenticate(user=self.manager)
        
        # Create file with invalid UTF-8 encoding
        invalid_csv = SimpleUploadedFile(
            "test.csv",
            b'\xff\xfe\x00\x00invalid',  # Invalid UTF-8 bytes
            content_type="text/csv"
        )
        
        url = reverse('csv_processor:csv-import')
        response = self.client.post(url, {'csv_file': invalid_csv}, format='multipart')
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('Invalid CSV file encoding', response.data['error'])


class CSVWorkflowViewTest(CSVProcessorViewsTest):
    """Test CSV workflow view."""
    
    def test_workflow_as_manager(self):
        """Test CSV workflow as manager (should succeed)."""
        self.client.force_authenticate(user=self.manager)
        
        url = reverse('csv_processor:csv-workflow-run')
        response = self.client.post(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('message', response.data)
        self.assertIn('workflow_results', response.data)
        
        # Check workflow results structure
        workflow_results = response.data['workflow_results']
        expected_keys = [
            'export_success', 'process_success', 'import_success',
            'export_count', 'import_results', 'errors'
        ]
        for key in expected_keys:
            self.assertIn(key, workflow_results)
    
    def test_workflow_as_associate(self):
        """Test CSV workflow as associate (should fail)."""
        self.client.force_authenticate(user=self.associate)
        
        url = reverse('csv_processor:csv-workflow-run')
        response = self.client.post(url)
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
    
    def test_workflow_with_pending_tickets(self):
        """Test workflow with pending tickets."""
        self.client.force_authenticate(user=self.manager)
        
        url = reverse('csv_processor:csv-workflow-run')
        response = self.client.post(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        workflow_results = response.data['workflow_results']
        self.assertTrue(workflow_results['export_success'])
        self.assertEqual(workflow_results['export_count'], 3)
        
        # Verify some tickets were processed
        updated_tickets = Ticket.objects.exclude(status='pending').count()
        self.assertGreater(updated_tickets, 0)
    
    def test_workflow_without_pending_tickets(self):
        """Test workflow without pending tickets."""
        self.client.force_authenticate(user=self.manager)
        
        # Change all tickets to draft status
        Ticket.objects.update(status='draft')
        
        url = reverse('csv_processor:csv-workflow-run')
        response = self.client.post(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        workflow_results = response.data['workflow_results']
        self.assertTrue(workflow_results['export_success'])
        self.assertEqual(workflow_results['export_count'], 0)
        self.assertIn('No pending tickets to process', workflow_results['errors'])


class CSVWorkflowStatusViewTest(CSVProcessorViewsTest):
    """Test CSV workflow status view."""
    
    def test_status_as_authenticated_user(self):
        """Test workflow status as authenticated user (should succeed)."""
        self.client.force_authenticate(user=self.associate)
        
        url = reverse('csv_processor:csv-workflow-status')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Check response structure
        expected_keys = ['total_tickets', 'draft', 'review', 'pending', 'open', 'closed']
        for key in expected_keys:
            self.assertIn(key, response.data)
        
        # Check values match our test data
        self.assertEqual(response.data['total_tickets'], 3)
        self.assertEqual(response.data['pending'], 3)
        self.assertEqual(response.data['draft'], 0)
    
    def test_status_unauthenticated(self):
        """Test workflow status without authentication (should fail)."""
        url = reverse('csv_processor:csv-workflow-status')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_status_after_workflow(self):
        """Test workflow status after running workflow."""
        self.client.force_authenticate(user=self.manager)
        
        # Run workflow first
        workflow_url = reverse('csv_processor:csv-workflow-run')
        self.client.post(workflow_url)
        
        # Check status
        status_url = reverse('csv_processor:csv-workflow-status')
        response = self.client.get(status_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Should have fewer pending tickets after workflow
        self.assertLess(response.data['pending'], 3)
        
        # Should have some open or closed tickets
        total_processed = response.data['open'] + response.data['closed']
        self.assertGreater(total_processed, 0)


class CSVProcessorIntegrationTest(CSVProcessorViewsTest):
    """Integration tests for CSV processor functionality."""
    
    def test_complete_csv_workflow_integration(self):
        """Test complete CSV workflow integration."""
        self.client.force_authenticate(user=self.manager)
        
        # Step 1: Check initial status
        status_url = reverse('csv_processor:csv-workflow-status')
        initial_response = self.client.get(status_url)
        self.assertEqual(initial_response.data['pending'], 3)
        
        # Step 2: Export CSV
        export_url = reverse('csv_processor:csv-export')
        export_response = self.client.get(export_url)
        self.assertEqual(export_response.status_code, status.HTTP_200_OK)
        
        # Step 3: Run complete workflow
        workflow_url = reverse('csv_processor:csv-workflow-run')
        workflow_response = self.client.post(workflow_url)
        self.assertEqual(workflow_response.status_code, status.HTTP_200_OK)
        
        workflow_results = workflow_response.data['workflow_results']
        self.assertTrue(workflow_results['export_success'])
        self.assertTrue(workflow_results['process_success'])
        self.assertTrue(workflow_results['import_success'])
        
        # Step 4: Check final status
        final_response = self.client.get(status_url)
        self.assertLess(final_response.data['pending'], 3)
        
        # Verify total tickets remain the same
        self.assertEqual(final_response.data['total_tickets'], 3)
    
    def test_manual_export_import_workflow(self):
        """Test manual export and import workflow."""
        self.client.force_authenticate(user=self.manager)
        
        # Step 1: Export CSV
        export_url = reverse('csv_processor:csv-export')
        export_response = self.client.get(export_url)
        csv_content = export_response.content.decode('utf-8')
        
        # Step 2: Manually process CSV (simulate external system)
        lines = csv_content.strip().split('\n')
        header = lines[0]
        data_lines = lines[1:]
        
        # Update all statuses to 'open'
        processed_lines = [header]
        for line in data_lines:
            parts = line.split(',')
            # Find status column and update it
            status_index = header.split(',').index('status')
            parts[status_index] = 'open'
            processed_lines.append(','.join(parts))
        
        processed_csv = '\n'.join(processed_lines)
        
        # Step 3: Import processed CSV
        csv_file = SimpleUploadedFile(
            "processed.csv",
            processed_csv.encode('utf-8'),
            content_type="text/csv"
        )
        
        import_url = reverse('csv_processor:csv-import')
        import_response = self.client.post(import_url, {'csv_file': csv_file}, format='multipart')
        
        self.assertEqual(import_response.status_code, status.HTTP_200_OK)
        
        # Step 4: Verify all tickets are now 'open'
        open_tickets = Ticket.objects.filter(status='open').count()
        self.assertEqual(open_tickets, 3)
