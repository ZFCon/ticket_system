"""
CSV processing services for ticket management using django-import-export.
"""

import random
import io
from typing import Dict, Any
from django.http import HttpResponse
from django.utils import timezone
from tablib import Dataset
from .resources import PendingTicketResource, TicketStatusUpdateResource
from apps.users.models import User


class CSVExportService:
    """Service for exporting tickets to CSV format using django-import-export."""
    
    @staticmethod
    def export_pending_tickets(user=None) -> HttpResponse:
        """
        Export pending tickets to CSV format.
        
        Args:
            user: User requesting the export (for filtering)
        
        Returns:
            HttpResponse: CSV file response
        """
        resource = PendingTicketResource(user=user)
        dataset = resource.export()
        
        # Create CSV response
        response = HttpResponse(
            dataset.csv,
            content_type='text/csv'
        )
        
        # Customize filename based on user type
        if user and hasattr(user, 'role') and user.role == User.ROLE_ASSOCIATE:
            filename = f"my_pending_tickets_{timezone.now().strftime('%Y%m%d_%H%M%S')}.csv"
        else:
            filename = f"pending_tickets_{timezone.now().strftime('%Y%m%d_%H%M%S')}.csv"
            
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        
        return response
    
    @staticmethod
    def export_pending_tickets_to_string(user=None) -> str:
        """
        Export pending tickets to CSV string format.
        
        Args:
            user: User requesting the export (for filtering)
        
        Returns:
            str: CSV content as string
        """
        resource = PendingTicketResource(user=user)
        dataset = resource.export()
        return dataset.csv


class CSVProcessorService:
    """Service for simulating external CSV processing."""
    
    @staticmethod
    def process_csv_content(csv_content: str) -> str:
        """
        Process CSV content by randomly updating ticket statuses.
        
        Simulates external system processing:
        - 30% remain pending
        - 30% become open
        - 30% become closed
        - 10% buffer for rounding
        
        Args:
            csv_content (str): Original CSV content
            
        Returns:
            str: Processed CSV content with updated statuses
        """
        # Load CSV into dataset
        dataset = Dataset()
        dataset.csv = csv_content
        
        if not dataset.headers or len(dataset) == 0:
            return csv_content
        
        # Find status column index
        try:
            status_index = dataset.headers.index('status')
        except ValueError:
            # If no status column, return original
            return csv_content
        
        total_rows = len(dataset)
        
        # Calculate distribution
        pending_count = int(total_rows * 0.3)
        open_count = int(total_rows * 0.3)
        closed_count = int(total_rows * 0.3)
        remaining = total_rows - (pending_count + open_count + closed_count)
        
        # Create status assignments
        status_assignments = (
            ['pending'] * pending_count +
            ['open'] * open_count +
            ['closed'] * closed_count +
            ['pending'] * remaining  # Assign remaining to pending
        )
        
        # Shuffle to randomize
        random.shuffle(status_assignments)
        
        # Create new dataset with updated statuses
        new_dataset = Dataset()
        new_dataset.headers = dataset.headers
        
        # Update status for each row
        for i, row in enumerate(dataset):
            new_row = list(row)  # Convert tuple to list
            new_row[status_index] = status_assignments[i]
            new_dataset.append(new_row)
        
        return new_dataset.csv


class CSVImportService:
    """Service for importing processed CSV files using django-import-export."""
    
    @staticmethod
    def import_csv_content(csv_content: str) -> Dict[str, Any]:
        """
        Import processed CSV content and update ticket statuses.
        
        Args:
            csv_content (str): Processed CSV content
            
        Returns:
            Dict[str, Any]: Import results summary
        """
        resource = TicketStatusUpdateResource()
        dataset = Dataset()
        dataset.csv = csv_content
        
        # Perform dry run first to validate
        dry_run_result = resource.import_data(dataset, dry_run=True)
        
        results = {
            'total_processed': len(dataset),
            'updated_tickets': 0,
            'errors': [],
            'status_counts': {
                'pending': 0,
                'open': 0,
                'closed': 0
            },
            'dry_run_errors': []
        }
        
        # Check for dry run errors
        if dry_run_result.has_errors():
            for error in dry_run_result.row_errors():
                results['dry_run_errors'].append(f"Row {error[0]}: {error[1]}")
            return results
        
        # Perform actual import
        import_result = resource.import_data(dataset, dry_run=False)
        
        if import_result.has_errors():
            for error in import_result.row_errors():
                results['errors'].append(f"Row {error[0]}: {error[1]}")
        
        # Count status updates
        for row in dataset:
            if 'status' in dataset.headers:
                status_index = dataset.headers.index('status')
                status = row[status_index]
                if status in results['status_counts']:
                    results['status_counts'][status] += 1
        
        results['updated_tickets'] = len([r for r in import_result.rows if r.import_type == 'update'])
        
        return results


class CSVWorkflowService:
    """Service for managing the complete CSV workflow."""
    
    @staticmethod
    def run_complete_workflow() -> Dict[str, Any]:
        """
        Run the complete CSV workflow: export -> process -> import.
        
        Returns:
            Dict[str, Any]: Workflow results summary
        """
        workflow_results = {
            'export_success': False,
            'process_success': False,
            'import_success': False,
            'export_count': 0,
            'import_results': None,
            'errors': []
        }
        
        try:
            # Step 1: Export pending tickets
            csv_content = CSVExportService.export_pending_tickets_to_string()
            
            # Count exported tickets
            dataset = Dataset()
            dataset.csv = csv_content
            workflow_results['export_count'] = len(dataset)
            workflow_results['export_success'] = True
            
            if workflow_results['export_count'] == 0:
                workflow_results['errors'].append("No pending tickets to process")
                return workflow_results
            
            # Step 2: Process CSV (simulate external system)
            processed_csv = CSVProcessorService.process_csv_content(csv_content)
            workflow_results['process_success'] = True
            
            # Step 3: Import processed CSV
            import_results = CSVImportService.import_csv_content(processed_csv)
            workflow_results['import_results'] = import_results
            workflow_results['import_success'] = len(import_results['errors']) == 0
            
            if import_results['errors']:
                workflow_results['errors'].extend(import_results['errors'])
            
        except Exception as e:
            workflow_results['errors'].append(f"Workflow error: {str(e)}")
        
        return workflow_results
    
    @staticmethod
    def get_workflow_summary() -> Dict[str, Any]:
        """
        Get summary of current ticket status distribution.
        
        Returns:
            Dict[str, Any]: Status distribution summary
        """
        from apps.tickets.models import Ticket
        
        return {
            'total_tickets': Ticket.objects.filter(is_deleted=False).count(),
            'draft': Ticket.objects.filter(status='draft', is_deleted=False).count(),
            'review': Ticket.objects.filter(status='review', is_deleted=False).count(),
            'pending': Ticket.objects.filter(status='pending', is_deleted=False).count(),
            'open': Ticket.objects.filter(status='open', is_deleted=False).count(),
            'closed': Ticket.objects.filter(status='closed', is_deleted=False).count(),
        }
