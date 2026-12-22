from datetime import timedelta

from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.html import format_html

from .models import (Comment, FlashSale, FlashSaleItem, Order, OrderItem, Product,
                     ProductImage, ShopSettings)

admin.site.site_header = "PaintPro Administration"
admin.site.site_title = "PaintPro Admin"


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 3
    readonly_fields = ["preview"]

    @admin.display(description="Preview")
    def preview(self, obj):
        if obj.image:
            return format_html('<img src="{}" height="80">', obj.image.url)
        return "-"


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["name", "category", "price", "discount_price", "stock", "is_active"]
    list_editable = ["price", "discount_price", "stock", "is_active"]
    search_fields = ["name", "description"]
    list_filter = ["category", "is_active"]
    inlines = [ProductImageInline]


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ["author_name", "product", "content", "is_visible", "created_at"]
    list_editable = ["is_visible"]
    search_fields = ["author_name", "content"]


@admin.register(ShopSettings)
class ShopSettingsAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not ShopSettings.objects.exists()


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0

    # Items are locked once the stock has been taken
    def has_add_permission(self, request, obj=None):
        return not (obj and obj.stock_taken)

    def has_change_permission(self, request, obj=None):
        return not (obj and obj.stock_taken)

    def has_delete_permission(self, request, obj=None):
        return not (obj and obj.stock_taken)


class OverdueFilter(admin.SimpleListFilter):
    title = "waiting time"
    parameter_name = "overdue"

    def lookups(self, request, model_admin):
        return [("yes", "Pending for more than 48 hours")]

    def queryset(self, request, queryset):
        if self.value() == "yes":
            return queryset.filter(
                status=Order.Status.PENDING,
                created_at__lte=timezone.now() - timedelta(hours=48))
        return queryset


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ["id", "customer_name", "customer_phone", "total", "status",
                    "overdue", "created_at"]
    list_filter = ["status", OverdueFilter]
    search_fields = ["customer_name", "customer_phone"]
    readonly_fields = ["status", "created_at", "user"]
    inlines = [OrderItemInline]
    actions = ["confirm", "deliver", "cancel"]

    @admin.display(boolean=True, description="Over 48h")
    def overdue(self, obj):
        return obj.is_overdue

    def change_status(self, request, queryset, status):
        for order in queryset:
            try:
                order.set_status(status)
            except ValidationError as error:
                self.message_user(
                    request, f"Order #{order.pk}: {error.messages[0]}", messages.ERROR)
            else:
                self.message_user(request, f"Order #{order.pk} is now {status}.")

    @admin.action(description="Confirm (reduces stock)")
    def confirm(self, request, queryset):
        self.change_status(request, queryset, Order.Status.CONFIRMED)

    @admin.action(description="Mark as delivered")
    def deliver(self, request, queryset):
        self.change_status(request, queryset, Order.Status.DELIVERED)

    @admin.action(description="Cancel (returns stock)")
    def cancel(self, request, queryset):
        self.change_status(request, queryset, Order.Status.CANCELLED)

    def has_delete_permission(self, request, obj=None):
        if obj and obj.stock_taken:
            return False
        return super().has_delete_permission(request, obj)

    def delete_queryset(self, request, queryset):
        if queryset.filter(stock_taken=True).exists():
            self.message_user(
                request, "Cancel confirmed orders before deleting them.", messages.WARNING)
        queryset.filter(stock_taken=False).delete()


class FlashSaleItemInline(admin.TabularInline):
    model = FlashSaleItem
    extra = 3
    autocomplete_fields = ["product"]


@admin.register(FlashSale)
class FlashSaleAdmin(admin.ModelAdmin):
    list_display = ["title", "starts_at", "ends_at", "is_active"]
    list_editable = ["is_active"]
    inlines = [FlashSaleItemInline]
