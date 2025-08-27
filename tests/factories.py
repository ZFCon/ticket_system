"""
Factory Boy factories for creating test data.
"""

import factory
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import date, timedelta
from faker import Faker

fake = Faker()
User = get_user_model()


class UserFactory(factory.django.DjangoModelFactory):
    """Factory for creating User instances."""
    
    class Meta:
        model = User
    
    username = factory.Sequence(lambda n: f"user{n}")
    email = factory.LazyAttribute(lambda obj: f"{obj.username}@example.com")
    first_name = factory.Faker('first_name')
    last_name = factory.Faker('last_name')
    role = "Associate"
    is_active = True


class AssociateUserFactory(UserFactory):
    """Factory for creating Associate users."""
    role = "Associate"


class ManagerUserFactory(UserFactory):
    """Factory for creating Manager users."""
    role = "Manager"


class TicketFactory(factory.django.DjangoModelFactory):
    """Factory for creating Ticket instances."""
    
    class Meta:
        model = 'tickets.Ticket'
    
    title = factory.Faker('sentence', nb_words=4)
    description = factory.Faker('paragraph', nb_sentences=3)
    severity = factory.Iterator(['Very High', 'High', 'Medium', 'Low', 'Easy'])
    status = factory.Iterator(['Draft', 'Review', 'Pending', 'Open', 'Closed'])
    due_date = factory.LazyFunction(lambda: date.today() + timedelta(days=7))
    created_by = factory.SubFactory(AssociateUserFactory)
    reviewed_by = None
    is_deleted = False


class DraftTicketFactory(TicketFactory):
    """Factory for creating Draft tickets."""
    status = 'Draft'


class ReviewTicketFactory(TicketFactory):
    """Factory for creating Review tickets."""
    status = 'Review'
    reviewed_by = factory.SubFactory(ManagerUserFactory)


class PendingTicketFactory(TicketFactory):
    """Factory for creating Pending tickets."""
    status = 'Pending'
    reviewed_by = factory.SubFactory(ManagerUserFactory)


class TicketHistoryFactory(factory.django.DjangoModelFactory):
    """Factory for creating TicketHistory instances."""
    
    class Meta:
        model = 'tickets.TicketHistory'
    
    ticket = factory.SubFactory(TicketFactory)
    action_type = factory.Iterator(['created', 'status_changed', 'severity_changed', 'edited', 'reviewed', 'deleted'])
    old_value = factory.Faker('word')
    new_value = factory.Faker('word')
    reason = factory.Faker('sentence')
    changed_by = factory.SubFactory(UserFactory)
