"""
Django import-export resources for CSV processing.
"""

from import_export import resources, fields
from import_export.widgets import ForeignKeyWidget
from apps.tickets.models import Ticket
from apps.users.models import User


class TicketResource(resources.ModelResource):
    """
    Resource for importing/exporting Ticket data.
    """
    
    # Custom fields for better CSV handling
    ticket_id = fields.Field(attribute='id', column_name='ticket_id')
    created_by_username = fields.Field(
        attribute='created_by',
        column_name='created_by',
        widget=ForeignKeyWidget(User, 'username')
    )
    
    class Meta:
        model = Ticket
        fields = (
            'ticket_id',
            'ticket_number', 
            'title',
            'description',
            'severity',
            'status',
            'due_date',
            'created_by_username',
            'created_at'
        )
        export_order = fields
        
    def dehydrate_created_at(self, ticket):
        """Format created_at for export."""
        return ticket.created_at.isoformat()
    
    def dehydrate_due_date(self, ticket):
        """Format due_date for export."""
        return ticket.due_date.isoformat()


class PendingTicketResource(TicketResource):
    """
    Specialized resource for pending tickets export.
    """
    
    def __init__(self, user=None):
        """Initialize with optional user for filtering."""
        super().__init__()
        self.user = user
    
    def get_queryset(self):
        """Filter to only pending, non-deleted tickets created by the user."""
        queryset = Ticket.objects.filter(
            status=Ticket.STATUS_PENDING,
            is_deleted=False
        ).select_related('created_by').order_by('-created_at')
        
        # Filter by user if provided (for associates to see only their tickets)
        if self.user and hasattr(self.user, 'role') and self.user.role == User.ROLE_ASSOCIATE:
            queryset = queryset.filter(created_by=self.user)
        
        return queryset


class TicketStatusUpdateResource(resources.ModelResource):
    """
    Resource for importing ticket status updates from processed CSV.
    """
    
    ticket_id = fields.Field(attribute='id', column_name='ticket_id')
    
    class Meta:
        model = Ticket
        fields = ('ticket_id', 'status')
        import_id_fields = ('ticket_id',)
        
    def before_import_row(self, row, **kwargs):
        """
        Process row before import to validate and prepare data.
        """
        # Ensure we only update the status field
        allowed_fields = {'ticket_id', 'status'}
        row_keys = set(row.keys())
        
        # Remove any extra fields that shouldn't be updated
        for key in row_keys - allowed_fields:
            if key in row:
                del row[key]
    
    def after_import_instance(self, instance, new, **kwargs):
        """
        Create history entry after updating ticket status.
        """
        if not new and hasattr(instance, '_original_status'):
            old_status = instance._original_status
            new_status = instance.status
            
            if old_status != new_status:
                from apps.tickets.models import TicketHistory
                TicketHistory.objects.create(
                    ticket=instance,
                    changed_by=None,  # System change
                    action='status_updated',
                    old_status=old_status,
                    new_status=new_status,
                    old_value=old_status,
                    new_value=new_status,
                    reason='Automated CSV import processing'
                )
    
    def before_save_instance(self, instance, using_transactions, dry_run):
        """
        Store original status before saving.
        """
        if instance.pk:
            try:
                original = Ticket.objects.get(pk=instance.pk)
                instance._original_status = original.status
            except Ticket.DoesNotExist:
                instance._original_status = None
