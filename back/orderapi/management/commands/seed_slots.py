from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.core.management.base import BaseCommand
from django.utils import timezone

from orderapi.models import DeliverySlot

SHOP_TIME_ZONE = ZoneInfo('Europe/Riga')
WINDOWS = [(9, 12), (12, 15), (15, 18)]
DAYS = 7
CAPACITY = 100


class Command(BaseCommand):
    help = 'Adds the missing delivery slots for today and the next 7 days. Safe to run again.'

    def handle(self, *args, **options):
        now = timezone.now()
        today = now.astimezone(SHOP_TIME_ZONE).date()
        added = 0
        for day in (today + timedelta(days=n) for n in range(DAYS + 1)):
            for start_hour, end_hour in WINDOWS:
                start = datetime.combine(day, time(start_hour), SHOP_TIME_ZONE)
                end = datetime.combine(day, time(end_hour), SHOP_TIME_ZONE)
                if start > now and not DeliverySlot.objects.filter(start=start, end=end).exists():
                    DeliverySlot.objects.create(start=start, end=end, capacity=CAPACITY)
                    added += 1
        self.stdout.write(f'Added {added} delivery slots.')
