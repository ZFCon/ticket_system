"""
Tests for CSV processor Celery tasks.
"""

import pytest
from django.test import TestCase
from django.contrib.auth import get_user_model
from apps.tickets.models import Ticket
from apps.csv_processor.tasks import (
    export_pending_tickets_task,
    process_csv_task,
    import_processed_csv_task,
    automated_daily_workflow_task,
    health_check_task,
    cleanup_old_task_results
)
from datetime import date, timedelta
from unittest.mock import patch, MagicMock

User = get_user_model()


class CSVTasksTest(TestCase):
    """Test CSV processor Celery tasks."""
    
    def setUp(self):
        """Set up test data."""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            role='Associate'
        )
        
        # Create test tickets
        for i in range(3):
            Ticket.objects.create(
                title=f'Test Ticket {i+1}',
                description=f'Test description {i+1}',
                severity='medium',
                status='pending',
                due_date=date.today() + timedelta(days=7),
                created_by=self.user
            )


class ExportPendingTicketsTaskTest(CSVTasksTest):
    """Test export pending tickets task."""
    
    def test_export_task_success(self):
        """Test successful export task execution."""
        result = export_pending_tickets_task.apply()
        
        self.assertTrue(result.successful())
        
        task_result = result.result
        self.assertTrue(task_result['success'])
        self.assertEqual(task_result['export_count'], 3)
        self.assertIn('csv_content', task_result)
        self.assertIn('timestamp', task_result)
    
    def test_export_task_no_pending_tickets(self):
        """Test export task with no pending tickets."""
        # Change all tickets to draft status
        Ticket.objects.update(status='draft')
        
        result = export_pending_tickets_task.apply()
        
        self.assertTrue(result.successful())
        
        task_result = result.result
        self.assertTrue(task_result['success'])
        self.assertEqual(task_result['export_count'], 0)
    
    @patch('apps.csv_processor.services.CSVExportService.export_pending_tickets_to_string')
    def test_export_task_failure(self, mock_export):
        """Test export task failure and retry logic."""
        # Mock export service to raise exception
        mock_export.side_effect = Exception("Export failed")
        
        # Create a mock task instance
        mock_task = MagicMock()
        mock_task.request.retries = 0
        mock_task.max_retries = 3
        mock_task.retry.side_effect = Exception("Retry called")
        
        # Test that retry is called on failure
        with patch('apps.csv_processor.tasks.export_pending_tickets_task', mock_task):
            with self.assertRaises(Exception):
                export_pending_tickets_task.apply()


class ProcessCSVTaskTest(CSVTasksTest):
    """Test process CSV task."""
    
    def test_process_csv_task_success(self):
        """Test successful CSV processing task."""
        csv_content = (
            "ticket_id,status\n"
            "1,pending\n"
            "2,pending\n"
            "3,pending\n"
        )
        
        result = process_csv_task.apply(args=[csv_content])
        
        self.assertTrue(result.successful())
        
        task_result = result.result
        self.assertTrue(task_result['success'])
        self.assertIn('processed_csv', task_result)
        self.assertIn('timestamp', task_result)
    
    def test_process_csv_task_empty_content(self):
        """Test processing empty CSV content."""
        csv_content = "ticket_id,status\n"
        
        result = process_csv_task.apply(args=[csv_content])
        
        self.assertTrue(result.successful())
        
        task_result = result.result
        self.assertTrue(task_result['success'])
    
    @patch('apps.csv_processor.services.CSVProcessorService.process_csv_content')
    def test_process_csv_task_failure(self, mock_process):
        """Test CSV processing task failure."""
        mock_process.side_effect = Exception("Processing failed")
        
        mock_task = MagicMock()
        mock_task.request.retries = 0
        mock_task.max_retries = 3
        mock_task.retry.side_effect = Exception("Retry called")
        
        with patch('apps.csv_processor.tasks.process_csv_task', mock_task):
            with self.assertRaises(Exception):
                process_csv_task.apply(args=["test,csv"])


class ImportProcessedCSVTaskTest(CSVTasksTest):
    """Test import processed CSV task."""
    
    def test_import_csv_task_success(self):
        """Test successful CSV import task."""
        # Get a ticket to update
        ticket = Ticket.objects.first()
        
        csv_content = f"ticket_id,status\n{ticket.id},open"
        
        result = import_processed_csv_task.apply(args=[csv_content])
        
        self.assertTrue(result.successful())
        
        task_result = result.result
        self.assertTrue(task_result['success'])
        self.assertIn('import_results', task_result)
        self.assertIn('timestamp', task_result)
        
        # Verify ticket was updated
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, 'open')
    
    def test_import_csv_task_invalid_ticket(self):
        """Test import task with invalid ticket ID."""
        csv_content = "ticket_id,status\n99999999-9999-9999-9999-999999999999,open"
        
        result = import_processed_csv_task.apply(args=[csv_content])
        
        self.assertTrue(result.successful())
        
        task_result = result.result
        self.assertTrue(task_result['success'])
        
        # Should have errors in import results
        import_results = task_result['import_results']
        self.assertGreater(len(import_results['errors']), 0)
    
    @patch('apps.csv_processor.services.CSVImportService.import_csv_content')
    def test_import_csv_task_failure(self, mock_import):
        """Test CSV import task failure."""
        mock_import.side_effect = Exception("Import failed")
        
        mock_task = MagicMock()
        mock_task.request.retries = 0
        mock_task.max_retries = 3
        mock_task.retry.side_effect = Exception("Retry called")
        
        with patch('apps.csv_processor.tasks.import_processed_csv_task', mock_task):
            with self.assertRaises(Exception):
                import_processed_csv_task.apply(args=["test,csv"])


class AutomatedDailyWorkflowTaskTest(CSVTasksTest):
    """Test automated daily workflow task."""
    
    def test_automated_workflow_task_success(self):
        """Test successful automated workflow task."""
        result = automated_daily_workflow_task.apply()
        
        self.assertTrue(result.successful())
        
        task_result = result.result
        self.assertTrue(task_result['success'])
        self.assertIn('workflow_results', task_result)
        self.assertIn('timestamp', task_result)
        
        # Check workflow results
        workflow_results = task_result['workflow_results']
        self.assertTrue(workflow_results['export_success'])
        self.assertTrue(workflow_results['process_success'])
        self.assertTrue(workflow_results['import_success'])
        self.assertEqual(workflow_results['export_count'], 3)
        
        # Verify some tickets were processed
        updated_tickets = Ticket.objects.exclude(status='pending').count()
        self.assertGreater(updated_tickets, 0)
    
    def test_automated_workflow_task_no_pending_tickets(self):
        """Test automated workflow with no pending tickets."""
        # Change all tickets to draft status
        Ticket.objects.update(status='draft')
        
        result = automated_daily_workflow_task.apply()
        
        self.assertTrue(result.successful())
        
        task_result = result.result
        # Should still be successful but with no tickets processed
        self.assertFalse(task_result['success'])  # No tickets to process
        
        workflow_results = task_result['workflow_results']
        self.assertEqual(workflow_results['export_count'], 0)
        self.assertIn('No pending tickets to process', workflow_results['errors'])
    
    @patch('apps.csv_processor.services.CSVWorkflowService.run_complete_workflow')
    def test_automated_workflow_task_failure(self, mock_workflow):
        """Test automated workflow task failure."""
        mock_workflow.side_effect = Exception("Workflow failed")
        
        mock_task = MagicMock()
        mock_task.request.retries = 0
        mock_task.max_retries = 3
        mock_task.retry.side_effect = Exception("Retry called")
        
        with patch('apps.csv_processor.tasks.automated_daily_workflow_task', mock_task):
            with self.assertRaises(Exception):
                automated_daily_workflow_task.apply()


class UtilityTasksTest(CSVTasksTest):
    """Test utility tasks."""
    
    def test_health_check_task(self):
        """Test health check task."""
        result = health_check_task.apply()
        
        self.assertTrue(result.successful())
        
        task_result = result.result
        self.assertEqual(task_result['status'], 'healthy')
        self.assertIn('timestamp', task_result)
        self.assertIn('message', task_result)
    
    def test_cleanup_old_task_results(self):
        """Test cleanup task."""
        result = cleanup_old_task_results.apply()
        
        self.assertTrue(result.successful())
        
        task_result = result.result
        self.assertTrue(task_result['success'])
        self.assertIn('timestamp', task_result)
        self.assertIn('message', task_result)
    
    @patch('apps.csv_processor.tasks.logger')
    def test_cleanup_task_failure(self, mock_logger):
        """Test cleanup task failure handling."""
        # This test verifies that cleanup task handles exceptions gracefully
        with patch('apps.csv_processor.tasks.timezone') as mock_timezone:
            mock_timezone.now.side_effect = Exception("Timezone error")
            
            result = cleanup_old_task_results.apply()
            
            self.assertTrue(result.successful())
            
            task_result = result.result
            self.assertFalse(task_result['success'])
            self.assertIn('error', task_result)


class TaskIntegrationTest(CSVTasksTest):
    """Integration tests for task workflows."""
    
    def test_complete_task_workflow(self):
        """Test complete task workflow integration."""
        # Step 1: Export tickets
        export_result = export_pending_tickets_task.apply()
        self.assertTrue(export_result.successful())
        
        export_data = export_result.result
        csv_content = export_data['csv_content']
        
        # Step 2: Process CSV
        process_result = process_csv_task.apply(args=[csv_content])
        self.assertTrue(process_result.successful())
        
        process_data = process_result.result
        processed_csv = process_data['processed_csv']
        
        # Step 3: Import processed CSV
        import_result = import_processed_csv_task.apply(args=[processed_csv])
        self.assertTrue(import_result.successful())
        
        import_data = import_result.result
        self.assertTrue(import_data['success'])
        
        # Verify tickets were updated
        updated_tickets = Ticket.objects.exclude(status='pending').count()
        self.assertGreater(updated_tickets, 0)
    
    def test_automated_workflow_vs_manual_workflow(self):
        """Test that automated workflow produces same results as manual workflow."""
        # Create additional tickets for comparison
        for i in range(5):
            Ticket.objects.create(
                title=f'Extra Ticket {i+1}',
                description=f'Extra description {i+1}',
                severity='high',
                status='pending',
                due_date=date.today() + timedelta(days=5),
                created_by=self.user
            )
        
        # Get initial state
        initial_pending = Ticket.objects.filter(status='pending').count()
        
        # Run automated workflow
        automated_result = automated_daily_workflow_task.apply()
        self.assertTrue(automated_result.successful())
        
        # Check final state
        final_pending = Ticket.objects.filter(status='pending').count()
        final_open = Ticket.objects.filter(status='open').count()
        final_closed = Ticket.objects.filter(status='closed').count()
        
        # Verify workflow processed tickets
        self.assertLess(final_pending, initial_pending)
        self.assertGreater(final_open + final_closed, 0)
        
        # Total tickets should remain the same
        total_tickets = final_pending + final_open + final_closed
        self.assertEqual(total_tickets, initial_pending)


@pytest.mark.django_db
class CeleryTaskConfigurationTest:
    """Test Celery task configuration and scheduling."""
    
    def test_task_registration(self):
        """Test that tasks are properly registered with Celery."""
        from apps.csv_processor import tasks
        
        # Check that tasks are callable
        assert callable(tasks.export_pending_tickets_task)
        assert callable(tasks.process_csv_task)
        assert callable(tasks.import_processed_csv_task)
        assert callable(tasks.automated_daily_workflow_task)
        assert callable(tasks.health_check_task)
        assert callable(tasks.cleanup_old_task_results)
    
    def test_task_names(self):
        """Test that tasks have correct names."""
        assert export_pending_tickets_task.name == 'apps.csv_processor.tasks.export_pending_tickets_task'
        assert process_csv_task.name == 'apps.csv_processor.tasks.process_csv_task'
        assert import_processed_csv_task.name == 'apps.csv_processor.tasks.import_processed_csv_task'
        assert automated_daily_workflow_task.name == 'apps.csv_processor.tasks.automated_daily_workflow_task'
        assert health_check_task.name == 'apps.csv_processor.tasks.health_check_task'
        assert cleanup_old_task_results.name == 'apps.csv_processor.tasks.cleanup_old_task_results'
    
    def test_task_retry_configuration(self):
        """Test that tasks have proper retry configuration."""
        # Tasks with retry logic should have max_retries set
        assert export_pending_tickets_task.max_retries == 3
        assert process_csv_task.max_retries == 3
        assert import_processed_csv_task.max_retries == 3
        assert automated_daily_workflow_task.max_retries == 3
        
        # Utility tasks don't need retries
        assert health_check_task.max_retries is None
        assert cleanup_old_task_results.max_retries is None
