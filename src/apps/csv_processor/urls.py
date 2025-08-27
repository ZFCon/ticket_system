"""
URL patterns for CSV processor app.
"""

from django.urls import path
from .views import (
    CSVExportView, CSVImportView, CSVWorkflowView, CSVWorkflowStatusView
)

app_name = 'csv_processor'

urlpatterns = [
    # CSV Export/Import
    path('export/', CSVExportView.as_view(), name='csv-export'),
    path('import/', CSVImportView.as_view(), name='csv-import'),
    
    # Automated Workflow
    path('workflow/run/', CSVWorkflowView.as_view(), name='csv-workflow-run'),
    path('workflow/status/', CSVWorkflowStatusView.as_view(), name='csv-workflow-status'),
]
