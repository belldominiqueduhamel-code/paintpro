from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand
from django.utils import timezone

from shop.models import Order


class Command(BaseCommand):
    help = "Email the admin about orders pending for more than 48 hours (once per order)."

    def add_arguments(self, parser):
        parser.add_argument("--hours", type=float, default=48,
                            help="Waiting time in hours (use 0 to test).")

    def handle(self, *args, **options):
        hours = options["hours"]
        limit = timezone.now() - timedelta(hours=hours)
        orders = list(
            Order.objects.filter(
                status=Order.Status.PENDING,
                reminder_sent_at__isnull=True,
                created_at__lte=limit,
            ).prefetch_related("items"))
        if not orders:
            self.stdout.write("No pending order to report.")
            return

        lines = []
        for order in orders:
            items = ", ".join(str(item) for item in order.items.all())
            when = timezone.localtime(order.created_at).strftime("%d/%m/%Y %H:%M")
            lines.append(
                f"Order #{order.pk} - {order.customer_name} "
                f"({order.customer_phone or 'no phone'})\n"
                f"  {items} - total {int(order.total):,} FCFA - placed {when}")
        body = (
            f"These orders have been pending for more than {hours:g} hours:\n\n"
            + "\n\n".join(lines)
            + "\n\nOpen the admin page to confirm or cancel them.")
        subject = f"PaintPro: {len(orders)} order(s) pending for more than {hours:g} hours"

        # If sending fails, an error is raised and nothing is marked as sent
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [settings.ADMIN_NOTIFY_EMAIL])
        Order.objects.filter(pk__in=[o.pk for o in orders]).update(
            reminder_sent_at=timezone.now())
        self.stdout.write(self.style.SUCCESS(f"Email sent for {len(orders)} order(s)."))
