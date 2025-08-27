"""
DRF serializers for Ticket models.
"""

from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import Ticket, TicketHistory
from ..ai_integration.services import ai_service

User = get_user_model()


class TicketHistorySerializer(serializers.ModelSerializer):
    """
    Serializer for TicketHistory model.
    """
    changed_by = serializers.StringRelatedField()
    
    class Meta:
        model = TicketHistory
        fields = [
            'id', 'action_type', 'old_value', 'new_value', 
            'reason', 'changed_by', 'timestamp'
        ]


class TicketSerializer(serializers.ModelSerializer):
    """
    Serializer for Ticket model.
    """
    created_by = serializers.StringRelatedField(read_only=True)
    reviewed_by = serializers.StringRelatedField(read_only=True)
    history = TicketHistorySerializer(many=True, read_only=True)
    
    class Meta:
        model = Ticket
        fields = [
            'id', 'ticket_number', 'title', 'description', 'severity', 
            'status', 'due_date', 'created_by', 'reviewed_by', 
            'created_at', 'updated_at', 'history'
        ]
        read_only_fields = [
            'id', 'ticket_number', 'created_by', 'reviewed_by', 
            'created_at', 'updated_at', 'history'
        ]


class TicketCreateSerializer(serializers.ModelSerializer):
    """
    Serializer for creating tickets.
    """
    ai_suggested_severity = serializers.CharField(read_only=True)
    
    class Meta:
        model = Ticket
        fields = [
            'title', 'description', 'severity', 'due_date', 'ai_suggested_severity'
        ]
    
    def to_representation(self, instance):
        """Add AI suggested severity to the response."""
        data = super().to_representation(instance)
        
        # Get AI suggestion for the created ticket
        if instance.title and instance.description:
            try:
                suggested_severity = ai_service.predict_severity(
                    instance.title, 
                    instance.description
                )
                data['ai_suggested_severity'] = suggested_severity
            except Exception as e:
                # If AI service fails, don't break the response
                data['ai_suggested_severity'] = Ticket.SEVERITY_MEDIUM  # default fallback
        
        return data
    
    def create(self, validated_data):
        """Create ticket with current user as creator."""
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)


class TicketUpdateSerializer(serializers.ModelSerializer):
    """
    Serializer for updating tickets.
    """
    
    class Meta:
        model = Ticket
        fields = ['title', 'description', 'due_date']
    
    def update(self, instance, validated_data):
        """Update ticket and reset status if in Review."""
        if instance.status == instance.STATUS_REVIEW:
            # Reset status to Draft when Associate edits a ticket in Review
            instance.status = instance.STATUS_DRAFT
            instance.reviewed_by = None
        
        return super().update(instance, validated_data)


class TicketReviewSerializer(serializers.Serializer):
    """
    Serializer for ticket review actions.
    """
    action = serializers.ChoiceField(choices=['approve', 'change_severity'])
    new_severity = serializers.ChoiceField(
        choices=Ticket.SEVERITY_CHOICES, 
        required=False
    )
    severity_change_reason = serializers.CharField(
        required=False, 
        allow_blank=False
    )
    
    def validate(self, attrs):
        """Validate review action data."""
        action = attrs.get('action')
        
        if action == 'change_severity':
            if not attrs.get('new_severity'):
                raise serializers.ValidationError(
                    "new_severity is required when changing severity."
                )
            if not attrs.get('severity_change_reason'):
                raise serializers.ValidationError(
                    "severity_change_reason is required when changing severity."
                )
        
        return attrs


class SeveritySuggestionSerializer(serializers.Serializer):
    """
    Serializer for AI severity suggestion requests.
    """
    title = serializers.CharField(max_length=200)
    description = serializers.CharField()


class SeveritySuggestionResponseSerializer(serializers.Serializer):
    """
    Serializer for AI severity suggestion responses.
    """
    suggested_severity = serializers.ChoiceField(choices=Ticket.SEVERITY_CHOICES)
    confidence = serializers.FloatField(min_value=0.0, max_value=1.0)
    reasoning = serializers.CharField()


class TicketListSerializer(serializers.ModelSerializer):
    """
    Lightweight serializer for ticket lists.
    """
    created_by = serializers.StringRelatedField()
    
    class Meta:
        model = Ticket
        fields = [
            'id', 'ticket_number', 'title', 'severity', 'status', 
            'due_date', 'created_by', 'created_at'
        ]


class TicketCSVSerializer(serializers.ModelSerializer):
    """
    Serializer for CSV export/import operations.
    """
    
    class Meta:
        model = Ticket
        fields = [
            'ticket_number', 'title', 'description', 'severity', 
            'status', 'due_date', 'created_at'
        ]
