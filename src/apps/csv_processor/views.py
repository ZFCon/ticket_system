"""
Views for CSV processing functionality.
"""

from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser
from drf_spectacular.utils import extend_schema, OpenApiResponse
from django.http import HttpResponse
from django.core.files.uploadedfile import InMemoryUploadedFile
from .services import CSVExportService, CSVImportService, CSVWorkflowService
from ..users.permissions import IsManager


class CSVExportView(APIView):
    """
    Export pending tickets to CSV format.
    Associates can export their own tickets, managers can export all tickets.
    """
    permission_classes = [IsAuthenticated]
    
    @extend_schema(
        summary="Export pending tickets to CSV",
        description="Export pending tickets to CSV format. Associates export their own tickets, managers export all tickets.",
        responses={
            200: OpenApiResponse(description="CSV file download"),
            403: OpenApiResponse(description="Permission denied"),
        }
    )
    def get(self, request):
        """
        Export pending tickets as CSV file.
        Associates get their own tickets, managers get all tickets.
        """
        try:
            return CSVExportService.export_pending_tickets()
        except Exception as e:
            return Response(
                {'error': f'Export failed: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class CSVImportView(APIView):
    """
    Import processed CSV file to update ticket statuses.
    """
    permission_classes = [IsAuthenticated, IsManager]
    parser_classes = [MultiPartParser, FormParser]
    
    @extend_schema(
        summary="Import processed CSV file",
        description="Import processed CSV file to update ticket statuses",
        request={
            'multipart/form-data': {
                'type': 'object',
                'properties': {
                    'csv_file': {
                        'type': 'string',
                        'format': 'binary',
                        'description': 'CSV file to import'
                    }
                },
                'required': ['csv_file']
            }
        },
        responses={
            200: {
                'type': 'object',
                'properties': {
                    'message': {'type': 'string'},
                    'results': {
                        'type': 'object',
                        'properties': {
                            'total_processed': {'type': 'integer'},
                            'updated_tickets': {'type': 'integer'},
                            'errors': {'type': 'array', 'items': {'type': 'string'}},
                            'status_counts': {
                                'type': 'object',
                                'properties': {
                                    'pending': {'type': 'integer'},
                                    'open': {'type': 'integer'},
                                    'closed': {'type': 'integer'}
                                }
                            }
                        }
                    }
                }
            },
            400: OpenApiResponse(description="Bad request"),
            403: OpenApiResponse(description="Permission denied"),
        }
    )
    def post(self, request):
        """
        Import processed CSV file.
        """
        if 'csv_file' not in request.FILES:
            return Response(
                {'error': 'No CSV file provided'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        csv_file = request.FILES['csv_file']
        
        # Validate file type
        if not csv_file.name.endswith('.csv'):
            return Response(
                {'error': 'File must be a CSV file'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            # Read CSV content
            csv_content = csv_file.read().decode('utf-8')
            
            # Import CSV
            results = CSVImportService.import_csv_content(csv_content)
            
            return Response({
                'message': 'CSV import completed',
                'results': results
            })
            
        except UnicodeDecodeError:
            return Response(
                {'error': 'Invalid CSV file encoding. Please use UTF-8.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {'error': f'Import failed: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class CSVWorkflowView(APIView):
    """
    Run the complete CSV workflow: export -> process -> import.
    """
    permission_classes = [IsAuthenticated, IsManager]
    
    @extend_schema(
        summary="Run complete CSV workflow",
        description="Execute the full automated workflow: export pending tickets, simulate processing, and import results",
        responses={
            200: {
                'type': 'object',
                'properties': {
                    'message': {'type': 'string'},
                    'workflow_results': {
                        'type': 'object',
                        'properties': {
                            'export_success': {'type': 'boolean'},
                            'process_success': {'type': 'boolean'},
                            'import_success': {'type': 'boolean'},
                            'export_count': {'type': 'integer'},
                            'import_results': {'type': 'object'},
                            'errors': {'type': 'array', 'items': {'type': 'string'}}
                        }
                    }
                }
            },
            403: OpenApiResponse(description="Permission denied"),
        }
    )
    def post(self, request):
        """
        Run the complete automated CSV workflow.
        """
        try:
            workflow_results = CSVWorkflowService.run_complete_workflow()
            
            return Response({
                'message': 'CSV workflow completed',
                'workflow_results': workflow_results
            })
            
        except Exception as e:
            return Response(
                {'error': f'Workflow failed: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class CSVWorkflowStatusView(APIView):
    """
    Get current ticket status distribution summary.
    """
    permission_classes = [IsAuthenticated]
    
    @extend_schema(
        summary="Get ticket status summary",
        description="Get current distribution of tickets by status",
        responses={
            200: {
                'type': 'object',
                'properties': {
                    'total_tickets': {'type': 'integer'},
                    'draft': {'type': 'integer'},
                    'review': {'type': 'integer'},
                    'pending': {'type': 'integer'},
                    'open': {'type': 'integer'},
                    'closed': {'type': 'integer'}
                }
            }
        }
    )
    def get(self, request):
        """
        Get ticket status distribution summary.
        """
        try:
            summary = CSVWorkflowService.get_workflow_summary()
            return Response(summary)
            
        except Exception as e:
            return Response(
                {'error': f'Failed to get status summary: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
