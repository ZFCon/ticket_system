from django.contrib import admin
from .models import Ticket, TicketHistory

@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    pass

@admin.register(TicketHistory)
class TicketHistoryAdmin(admin.ModelAdmin):
    pass