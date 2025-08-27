"""
URL patterns for tickets app.
"""

from django.urls import path
from .views import (
    TicketListCreateView, TicketDetailView, TicketReviewView,
    TicketHistoryView,
    SeveritySuggestionView
)

app_name = 'tickets'

urlpatterns = [
    # Main ticket CRUD operations
    path('', TicketListCreateView.as_view(), name='ticket-list-create'),
    path('<uuid:id>/', TicketDetailView.as_view(), name='ticket-detail'),
    
    # AI severity suggestion
    path('ai/suggest-severity/', SeveritySuggestionView.as_view(), name='ai-suggest-severity'),
    
    # Ticket review (manager only)
    path('<uuid:id>/review/', TicketReviewView.as_view(), name='ticket-review'),
    
    # Ticket history
    path('<uuid:id>/history/', TicketHistoryView.as_view(), name='ticket-history'),
]
