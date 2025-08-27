"""
DRF views for Ticket management.
"""

from rest_framework import status, generics
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from django.db.models import Q
from drf_spectacular.utils import extend_schema, OpenApiResponse
from django_filters.rest_framework import DjangoFilterBackend

from .models import Ticket, TicketHistory
from ..users.models import User
from .serializers import (
    TicketSerializer, TicketCreateSerializer, TicketUpdateSerializer,
    TicketHistorySerializer, TicketListSerializer, SeveritySuggestionSerializer,
    SeveritySuggestionResponseSerializer
)
from ..ai_integration.services import ai_service
from .filters import TicketFilter
from ..users.permissions import IsAssociate, IsManager


class TicketListCreateView(generics.ListCreateAPIView):
    """
    List all tickets or create a new ticket
    """
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_class = TicketFilter
    search_fields = ['title', 'description']
    ordering_fields = ['created_at', 'updated_at', 'due_date', 'severity']
    ordering = ['-created_at']
    
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return TicketCreateSerializer
        return TicketListSerializer
    
    def get_queryset(self):
        user = self.request.user
        queryset = Ticket.objects.select_related('created_by', 'reviewed_by').all()
        
        # Filter based on user role
        if user.role == User.ROLE_ASSOCIATE:
            # Associates can see their own tickets
            queryset = queryset.filter(created_by=user)
        
        return queryset
    
    @extend_schema(
        summary="List tickets",
        description="Get list of tickets based on user role and filters",
        responses={200: TicketListSerializer(many=True)}
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)
    
    @extend_schema(
        summary="Create ticket",
        description="Create a new ticket with AI severity suggestion",
        request=TicketCreateSerializer,
        responses={
            201: TicketSerializer,
            400: OpenApiResponse(description="Bad request"),
        }
    )
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)
    
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class SeveritySuggestionView(APIView):
    """
    Get AI severity suggestion for ticket content
    """
    permission_classes = [IsAuthenticated]
    
    @extend_schema(
        summary="Get AI severity suggestion",
        description="Get AI-powered severity suggestion based on ticket title and description",
        request=SeveritySuggestionSerializer,
        responses={
            200: SeveritySuggestionResponseSerializer,
            400: OpenApiResponse(description="Bad request"),
        }
    )
    def post(self, request):
        """
        Get AI severity suggestion
        """
        serializer = SeveritySuggestionSerializer(data=request.data)
        if serializer.is_valid():
            title = serializer.validated_data['title']
            description = serializer.validated_data['description']
            
            try:
                suggested_severity = ai_service.predict_severity(title, description)
                
                return Response({
                    'suggested_severity': suggested_severity,
                    'confidence': 0.85,  # Mock confidence score
                    'reasoning': f'Based on analysis of title and description, this ticket appears to be {suggested_severity} priority.'
                })
            except Exception as e:
                return Response(
                    {'error': f'AI service error: {str(e)}'},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class TicketDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update or delete a ticket
    """
    permission_classes = [IsAuthenticated]
    lookup_field = 'id'
    
    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return TicketUpdateSerializer
        return TicketSerializer
    
    def get_queryset(self):
        user = self.request.user
        queryset = Ticket.objects.select_related('created_by', 'reviewed_by').all()
        
        if user.role == User.ROLE_ASSOCIATE:
            # Associates can only access their own tickets
            queryset = queryset.filter(created_by=user)
        
        return queryset
    
    @extend_schema(
        summary="Get ticket details",
        description="Retrieve detailed information about a specific ticket",
        responses={
            200: TicketSerializer,
            404: OpenApiResponse(description="Ticket not found"),
        }
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)
    
    @extend_schema(
        summary="Update ticket",
        description="Update ticket information based on user role and ticket status",
        request=TicketUpdateSerializer,
        responses={
            200: TicketSerializer,
            400: OpenApiResponse(description="Bad request"),
            403: OpenApiResponse(description="Permission denied"),
            404: OpenApiResponse(description="Ticket not found"),
        }
    )
    def patch(self, request, *args, **kwargs):
        return super().patch(request, *args, **kwargs)
    
    @extend_schema(
        summary="Delete ticket",
        description="Soft delete a ticket (only allowed before pending status)",
        responses={
            204: OpenApiResponse(description="Ticket deleted"),
            403: OpenApiResponse(description="Permission denied"),
            404: OpenApiResponse(description="Ticket not found"),
        }
    )
    def delete(self, request, *args, **kwargs):
        ticket = self.get_object()
        
        # Only allow soft delete before pending status
        if ticket.status in [Ticket.STATUS_PENDING, Ticket.STATUS_OPEN, Ticket.STATUS_CLOSED]:
            return Response(
                {'error': 'Cannot delete ticket in current status'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        ticket.is_deleted = True
        ticket.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class TicketReviewView(APIView):
    """
    Manager review actions for tickets
    """
    permission_classes = [IsAuthenticated, IsManager]
    
    @extend_schema(
        summary="Review ticket",
        description="Manager can approve or change severity of a ticket",
        request={
            'application/json': {
                'type': 'object',
                'properties': {
                    'action': {
                        'type': 'string',
                        'enum': ['approve', 'change_severity'],
                        'description': 'Action to perform'
                    },
                    'new_severity': {
                        'type': 'string',
                        'enum': [Ticket.SEVERITY_VERY_HIGH, Ticket.SEVERITY_HIGH, Ticket.SEVERITY_MEDIUM, Ticket.SEVERITY_LOW, Ticket.SEVERITY_EASY],
                        'description': 'New severity (required for change_severity action)'
                    },
                    'reason': {
                        'type': 'string',
                        'description': 'Reason for severity change (required for change_severity action)'
                    }
                },
                'required': ['action']
            }
        },
        responses={
            200: TicketSerializer,
            400: OpenApiResponse(description="Bad request"),
            403: OpenApiResponse(description="Permission denied"),
            404: OpenApiResponse(description="Ticket not found"),
        }
    )
    def post(self, request, id):
        """
        Review a ticket - approve or change severity
        """
        ticket = get_object_or_404(Ticket, id=id)
        
        # Manager cannot review their own tickets
        if ticket.created_by == request.user:
            return Response(
                {'error': 'Cannot review your own ticket'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Only draft tickets can be reviewed
        if ticket.status != Ticket.STATUS_DRAFT:
            return Response(
                {'error': 'Only draft tickets can be reviewed'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        action = request.data.get('action')
        
        if action == 'approve':
            # Approve without changes
            ticket.status = Ticket.STATUS_PENDING
            ticket.save()
            
            # Create history entry
            TicketHistory.objects.create(
                ticket=ticket,
                changed_by=request.user,
                action_type=TicketHistory.ACTION_STATUS_CHANGED,
                old_value=Ticket.STATUS_DRAFT,
                new_value=Ticket.STATUS_PENDING
            )
            
        elif action == 'change_severity':
            new_severity = request.data.get('new_severity')
            severity_change_reason = request.data.get('reason')
            
            if not new_severity or not severity_change_reason:
                return Response(
                    {'error': 'new_severity and reason are required'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            old_severity = ticket.severity
            ticket.severity = new_severity
            
            # Determine new status based on severity change
            severity_levels = [
                Ticket.SEVERITY_EASY, 
                Ticket.SEVERITY_LOW, 
                Ticket.SEVERITY_MEDIUM, 
                Ticket.SEVERITY_HIGH, 
                Ticket.SEVERITY_VERY_HIGH
            ]
            old_level = severity_levels.index(old_severity)
            new_level = severity_levels.index(new_severity)
            
            if new_level > old_level:
                # Severity increased - escalate to review
                ticket.status = Ticket.STATUS_REVIEW
            else:
                # Severity decreased - approve
                ticket.status = Ticket.STATUS_PENDING
            
            ticket.save()
            
            # Create history entry
            TicketHistory.objects.create(
                ticket=ticket,
                changed_by=request.user,
                action_type=TicketHistory.ACTION_SEVERITY_CHANGED,
                old_value=old_severity,
                new_value=new_severity,
                reason=severity_change_reason
            )
            
        else:
            return Response(
                {'error': 'Invalid action'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        serializer = TicketSerializer(ticket)
        return Response(serializer.data)


class TicketHistoryView(generics.ListAPIView):
    """
    Get ticket history
    """
    permission_classes = [IsAuthenticated]
    serializer_class = TicketHistorySerializer
    
    @extend_schema(
        summary="Get ticket history",
        description="Retrieve history of changes for a specific ticket",
        responses={
            200: TicketHistorySerializer(many=True),
            404: OpenApiResponse(description="Ticket not found"),
        }
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)
    
    def get_queryset(self):
        ticket_id = self.kwargs['id']
        ticket = get_object_or_404(Ticket, id=ticket_id)
        
        # Check permissions
        user = self.request.user
        if user.role == User.ROLE_ASSOCIATE and ticket.created_by != user:
            return TicketHistory.objects.none()
        
        return TicketHistory.objects.filter(ticket=ticket).order_by('-timestamp')

