"""
Django filters for Ticket models.
"""

import django_filters
from django.db.models import Q
from .models import Ticket


class TicketFilter(django_filters.FilterSet):
    """
    Filter for Ticket model with various filtering options.
    """
    
    created_by = django_filters.NumberFilter(
        field_name='created_by__id',
        help_text="Filter by creator user ID (e.g., 1, 2, 3)",
        required=False
    )
    reviewed_by = django_filters.NumberFilter(
        field_name='reviewed_by__id',
        help_text="Filter by reviewer user ID (e.g., 1, 2, 3)",
        required=False
    )
    created_after = django_filters.DateTimeFilter(
        field_name='created_at',
        lookup_expr='gte',
        help_text="Filter tickets created after this date (e.g., 2024-01-01T00:00:00Z)",
        required=False
    )
    created_before = django_filters.DateTimeFilter(
        field_name='created_at',
        lookup_expr='lte',
        help_text="Filter tickets created before this date (e.g., 2024-12-31T23:59:59Z)",
        required=False
    )
    due_after = django_filters.DateTimeFilter(
        field_name='due_date',
        lookup_expr='gte',
        help_text="Filter tickets due after this date (e.g., 2024-01-01)",
        required=False
    )
    due_before = django_filters.DateTimeFilter(
        field_name='due_date',
        lookup_expr='lte',
        help_text="Filter tickets due before this date (e.g., 2024-12-31)",
        required=False
    )
    search = django_filters.CharFilter(
        method='filter_search',
        help_text="Search in title and description (e.g., 'bug report', 'urgent')",
        required=False
    )
    year = django_filters.NumberFilter(
        method='filter_year',
        help_text="Filter by ticket year (e.g., 2024, 2025)",
        required=False
    )
    include_deleted = django_filters.BooleanFilter(
        method='filter_include_deleted',
        help_text="Include soft-deleted tickets (true/false, 1/0)",
        required=False
    )
    
    class Meta:
        model = Ticket
        fields = [
            'status', 'severity', 'created_by', 'reviewed_by',
            'created_after', 'created_before', 'due_after', 'due_before',
            'search', 'year', 'include_deleted'
        ]
    
    def filter_search(self, queryset, name, value):
        """
        Search in title and description fields.
        """
        if value:
            return queryset.filter(
                Q(title__icontains=value) | Q(description__icontains=value)
            )
        return queryset
    
    def filter_year(self, queryset, name, value):
        """
        Filter by year from ticket number.
        """
        if value:
            return queryset.filter(ticket_number__contains=f'TKT-{value}-')
        return queryset
    
    def filter_include_deleted(self, queryset, name, value):
        """
        Include or exclude soft-deleted tickets.
        """
        if not value:
            # Default behavior - exclude deleted tickets
            return queryset.filter(is_deleted=False)
        # Include all tickets (including deleted)
        return queryset
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Apply default filter to exclude deleted tickets
        if not self.data.get('include_deleted'):
            self.queryset = self.queryset.filter(is_deleted=False)
