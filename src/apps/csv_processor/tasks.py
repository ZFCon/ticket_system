"""
Celery tasks for CSV processing automation.
"""

from celery import shared_task
from django.utils import timezone
from .services import CSVWorkflowService
import logging

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3)
def export_pending_tickets_task(self):
    """
    Celery task to export pending tickets to CSV.
    
    Returns:
        dict: Export results
    """
    try:
        from .services import CSVExportService
        
        logger.info("Starting CSV export task")
        
        # Export pending tickets (for tasks, export all tickets - no user filter)
        csv_content = CSVExportService.export_pending_tickets_to_string(user=None)
        
        # Count exported tickets
        from tablib import Dataset
        dataset = Dataset()
        dataset.csv = csv_content
        export_count = len(dataset)
        
        logger.info(f"CSV export completed: {export_count} tickets exported")
        
        return {
            'success': True,
            'export_count': export_count,
            'timestamp': timezone.now().isoformat(),
            'csv_content': csv_content
        }
        
    except Exception as exc:
        logger.error(f"CSV export task failed: {str(exc)}")
        
        # Retry the task
        if self.request.retries < self.max_retries:
            logger.info(f"Retrying CSV export task (attempt {self.request.retries + 1})")
            raise self.retry(countdown=60, exc=exc)
        
        return {
            'success': False,
            'error': str(exc),
            'timestamp': timezone.now().isoformat()
        }


@shared_task(bind=True, max_retries=3)
def process_csv_task(self, csv_content):
    """
    Celery task to process CSV content (simulate external system).
    
    Args:
        csv_content (str): CSV content to process
        
    Returns:
        dict: Processing results
    """
    try:
        from .services import CSVProcessorService
        
        logger.info("Starting CSV processing task")
        
        # Process CSV content
        processed_csv = CSVProcessorService.process_csv_content(csv_content)
        
        logger.info("CSV processing completed")
        
        return {
            'success': True,
            'timestamp': timezone.now().isoformat(),
            'processed_csv': processed_csv
        }
        
    except Exception as exc:
        logger.error(f"CSV processing task failed: {str(exc)}")
        
        # Retry the task
        if self.request.retries < self.max_retries:
            logger.info(f"Retrying CSV processing task (attempt {self.request.retries + 1})")
            raise self.retry(countdown=60, exc=exc)
        
        return {
            'success': False,
            'error': str(exc),
            'timestamp': timezone.now().isoformat()
        }


@shared_task(bind=True, max_retries=3)
def import_processed_csv_task(self, csv_content):
    """
    Celery task to import processed CSV and update ticket statuses.
    
    Args:
        csv_content (str): Processed CSV content to import
        
    Returns:
        dict: Import results
    """
    try:
        from .services import CSVImportService
        
        logger.info("Starting CSV import task")
        
        # Import processed CSV
        import_results = CSVImportService.import_csv_content(csv_content)
        
        logger.info(f"CSV import completed: {import_results['updated_tickets']} tickets updated")
        
        return {
            'success': True,
            'import_results': import_results,
            'timestamp': timezone.now().isoformat()
        }
        
    except Exception as exc:
        logger.error(f"CSV import task failed: {str(exc)}")
        
        # Retry the task
        if self.request.retries < self.max_retries:
            logger.info(f"Retrying CSV import task (attempt {self.request.retries + 1})")
            raise self.retry(countdown=60, exc=exc)
        
        return {
            'success': False,
            'error': str(exc),
            'timestamp': timezone.now().isoformat()
        }


@shared_task(bind=True, max_retries=3)
def automated_daily_workflow_task(self):
    """
    Celery task for the complete automated daily workflow.
    
    This task runs the full cycle:
    1. Export pending tickets
    2. Process CSV (simulate external system)
    3. Import processed CSV
    
    Returns:
        dict: Complete workflow results
    """
    try:
        logger.info("Starting automated daily workflow task")
        
        # Run complete workflow
        workflow_results = CSVWorkflowService.run_complete_workflow()
        
        # Log results
        if workflow_results['import_success']:
            logger.info(
                f"Automated workflow completed successfully: "
                f"{workflow_results['export_count']} tickets processed"
            )
        else:
            logger.warning(
                f"Automated workflow completed with errors: "
                f"{workflow_results.get('errors', [])}"
            )
        
        return {
            'success': workflow_results['import_success'],
            'workflow_results': workflow_results,
            'timestamp': timezone.now().isoformat()
        }
        
    except Exception as exc:
        logger.error(f"Automated workflow task failed: {str(exc)}")
        
        # Retry the task
        if self.request.retries < self.max_retries:
            logger.info(f"Retrying automated workflow task (attempt {self.request.retries + 1})")
            raise self.retry(countdown=300, exc=exc)  # 5 minute delay for workflow retries
        
        return {
            'success': False,
            'error': str(exc),
            'timestamp': timezone.now().isoformat()
        }


@shared_task
def cleanup_old_task_results():
    """
    Celery task to cleanup old task results and logs.
    
    This task can be scheduled to run periodically to clean up
    old task results and maintain system performance.
    """
    try:
        logger.info("Starting cleanup task")
        
        # This is a placeholder for cleanup logic
        # In a real system, you might clean up:
        # - Old CSV files
        # - Old task results
        # - Old log entries
        
        logger.info("Cleanup task completed")
        
        return {
            'success': True,
            'message': 'Cleanup completed',
            'timestamp': timezone.now().isoformat()
        }
        
    except Exception as exc:
        logger.error(f"Cleanup task failed: {str(exc)}")
        return {
            'success': False,
            'error': str(exc),
            'timestamp': timezone.now().isoformat()
        }


@shared_task
def health_check_task():
    """
    Simple health check task to verify Celery is working.
    
    Returns:
        dict: Health check results
    """
    return {
        'status': 'healthy',
        'timestamp': timezone.now().isoformat(),
        'message': 'Celery is working properly'
    }
