"""
Celery configuration for ticket_system project.
"""

import os
from celery import Celery
from celery.schedules import crontab

# Set the default Django settings module for the 'celery' program.
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ticket_system.settings.development')

app = Celery('ticket_system')

# Using a string here means the worker doesn't have to serialize
# the configuration object to child processes.
app.config_from_object('django.conf:settings', namespace='CELERY')

# Load task modules from all registered Django apps.
app.autodiscover_tasks()

# Celery Beat Schedule (for periodic tasks)
app.conf.beat_schedule = {
    # Automated daily CSV workflow - runs every night at 2 AM
    'automated-daily-workflow': {
        'task': 'apps.csv_processor.tasks.automated_daily_workflow_task',
        'schedule': crontab(hour=2, minute=0),  # 2:00 AM daily
    },
    
    # Health check task - runs every 5 minutes
    'health-check': {
        'task': 'apps.csv_processor.tasks.health_check_task',
        'schedule': 300.0,  # Every 5 minutes
    },
    
    # Cleanup task - runs weekly on Sunday at 3 AM
    'weekly-cleanup': {
        'task': 'apps.csv_processor.tasks.cleanup_old_task_results',
        'schedule': crontab(hour=3, minute=0, day_of_week=0),  # Sunday 3:00 AM
    },
}

app.conf.timezone = 'UTC'

@app.task(bind=True)
def debug_task(self):
    print(f'Request: {self.request!r}')
