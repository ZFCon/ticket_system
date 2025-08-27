"""
Custom DRF permission classes for role-based access control.
"""

from rest_framework import permissions


class IsAssociate(permissions.BasePermission):
    """
    Permission class to allow access only to Associate users.
    """
    
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            request.user.is_associate
        )


class IsManager(permissions.BasePermission):
    """
    Permission class to allow access only to Manager users.
    """
    
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            request.user.is_manager
        )


class IsAssociateOrManager(permissions.BasePermission):
    """
    Permission class to allow access to both Associate and Manager users.
    """
    
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            (request.user.is_associate or request.user.is_manager)
        )


class IsOwnerOrManager(permissions.BasePermission):
    """
    Permission class to allow access to ticket owners or managers.
    """
    
    def has_object_permission(self, request, view, obj):
        # Allow access if user is the owner of the ticket or a manager
        return (
            request.user == obj.created_by or 
            request.user.is_manager
        )


class CannotReviewOwnTicket(permissions.BasePermission):
    """
    Permission class to prevent managers from reviewing their own tickets.
    """
    
    def has_object_permission(self, request, view, obj):
        # For review actions, ensure manager is not reviewing their own ticket
        if hasattr(view, 'action') and view.action == 'review':
            return (
                request.user.is_manager and 
                request.user != obj.created_by and
                obj.status == 'Draft'
            )
        return True


class CanEditTicket(permissions.BasePermission):
    """
    Permission class for ticket editing based on business rules.
    """
    
    def has_object_permission(self, request, view, obj):
        return obj.can_be_edited_by(request.user)


class CanReviewTicket(permissions.BasePermission):
    """
    Permission class for ticket reviewing based on business rules.
    """
    
    def has_object_permission(self, request, view, obj):
        return obj.can_be_reviewed_by(request.user)
