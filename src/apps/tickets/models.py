"""
Ticket models for the ticket management system.
"""

import uuid
from datetime import datetime
from django.db import models
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

User = get_user_model()


class TicketManager(models.Manager):
    """Custom manager for Ticket model with soft delete support."""
    
    def get_queryset(self):
        """Return only non-deleted tickets by default."""
        return super().get_queryset().filter(is_deleted=False)
    
    def with_deleted(self):
        """Return all tickets including deleted ones."""
        return super().get_queryset()
    
    def deleted_only(self):
        """Return only deleted tickets."""
        return super().get_queryset().filter(is_deleted=True)


class Ticket(models.Model):
    """
    Ticket model representing a support ticket.
    """
    
    # Severity constants
    SEVERITY_VERY_HIGH = 'Very High'
    SEVERITY_HIGH = 'High'
    SEVERITY_MEDIUM = 'Medium'
    SEVERITY_LOW = 'Low'
    SEVERITY_EASY = 'Easy'
    
    SEVERITY_CHOICES = [
        (SEVERITY_VERY_HIGH, 'Very High'),
        (SEVERITY_HIGH, 'High'),
        (SEVERITY_MEDIUM, 'Medium'),
        (SEVERITY_LOW, 'Low'),
        (SEVERITY_EASY, 'Easy'),
    ]
    
    # Status constants
    STATUS_DRAFT = 'Draft'
    STATUS_REVIEW = 'Review'
    STATUS_PENDING = 'Pending'
    STATUS_OPEN = 'Open'
    STATUS_CLOSED = 'Closed'
    
    STATUS_CHOICES = [
        (STATUS_DRAFT, 'Draft'),
        (STATUS_REVIEW, 'Review'),
        (STATUS_PENDING, 'Pending'),
        (STATUS_OPEN, 'Open'),
        (STATUS_CLOSED, 'Closed'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ticket_number = models.CharField(max_length=20, unique=True, editable=False)
    title = models.CharField(max_length=200)
    description = models.TextField()
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES, default=SEVERITY_MEDIUM)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    due_date = models.DateField()
    
    # Relationships
    created_by = models.ForeignKey(
        User, 
        on_delete=models.CASCADE, 
        related_name='created_tickets'
    )
    reviewed_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='reviewed_tickets'
    )
    
    # Soft delete
    is_deleted = models.BooleanField(default=False)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Custom manager
    objects = TicketManager()
    
    class Meta:
        db_table = 'tickets'
        verbose_name = 'Ticket'
        verbose_name_plural = 'Tickets'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.ticket_number} - {self.title}"
    
    def save(self, *args, **kwargs):
        """Override save to generate ticket number."""
        if not self.ticket_number:
            self.ticket_number = self._generate_ticket_number()
        super().save(*args, **kwargs)
    
    def _generate_ticket_number(self):
        """Generate sequential ticket number in TKT-YYYY-XXXXXX format."""
        current_year = datetime.now().year
        
        # Get the last ticket number for the current year
        last_ticket = Ticket.objects.with_deleted().filter(
            ticket_number__startswith=f'TKT-{current_year}-'
        ).order_by('-ticket_number').first()
        
        if last_ticket:
            # Extract the sequence number and increment
            last_sequence = int(last_ticket.ticket_number.split('-')[-1])
            new_sequence = last_sequence + 1
        else:
            # First ticket of the year
            new_sequence = 1
        
        return f'TKT-{current_year}-{new_sequence:06d}'
    
    def soft_delete(self):
        """Soft delete the ticket (only allowed before Pending status)."""
        if self.status == self.STATUS_PENDING:
            raise ValidationError("Cannot delete tickets in Pending status or later.")
        self.is_deleted = True
        self.save()
    
    def can_be_reviewed_by(self, user):
        """Check if a user can review this ticket."""
        return (
            user.is_manager and 
            user != self.created_by and 
            self.status == self.STATUS_DRAFT
        )
    
    def can_be_edited_by(self, user):
        """Check if a user can edit this ticket."""
        if user == self.created_by:
            # Associates can edit their own tickets in Draft or Review status
            return self.status in [self.STATUS_DRAFT, self.STATUS_REVIEW]
        elif user.is_manager:
            # Managers can review tickets in Draft status
            return self.status == self.STATUS_DRAFT and user != self.created_by
        return False


class TicketHistory(models.Model):
    """
    Model to track changes made to tickets.
    """
    
    # Action type constants
    ACTION_CREATED = 'created'
    ACTION_STATUS_CHANGED = 'status_changed'
    ACTION_SEVERITY_CHANGED = 'severity_changed'
    ACTION_EDITED = 'edited'
    ACTION_REVIEWED = 'reviewed'
    ACTION_DELETED = 'deleted'
    
    ACTION_CHOICES = [
        (ACTION_CREATED, 'Created'),
        (ACTION_STATUS_CHANGED, 'Status Changed'),
        (ACTION_SEVERITY_CHANGED, 'Severity Changed'),
        (ACTION_EDITED, 'Edited'),
        (ACTION_REVIEWED, 'Reviewed'),
        (ACTION_DELETED, 'Deleted'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name='history')
    action_type = models.CharField(max_length=20, choices=ACTION_CHOICES)
    old_value = models.TextField(blank=True, null=True)
    new_value = models.TextField(blank=True, null=True)
    reason = models.TextField(blank=True, null=True)  # For severity changes
    changed_by = models.ForeignKey(User, on_delete=models.CASCADE)
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'ticket_history'
        verbose_name = 'Ticket History'
        verbose_name_plural = 'Ticket Histories'
        ordering = ['-timestamp']
    
    def __str__(self):
        return f"{self.ticket.ticket_number} - {self.action_type} by {self.changed_by.username}"
