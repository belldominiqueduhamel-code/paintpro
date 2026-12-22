from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models, transaction
from django.utils import timezone
from django.utils.functional import cached_property


class Category(models.Model):
    name = models.CharField(max_length=60)
    slug = models.SlugField(unique=True)
    description = models.CharField(max_length=160, blank=True)

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["id"]

    def __str__(self):
        return self.name


class Product(models.Model):
    category = models.ForeignKey(
        Category, null=True, blank=False, on_delete=models.PROTECT,
        related_name="products", help_text="Interior or exterior paint.")
    name = models.CharField(max_length=150)
    description = models.TextField()
    price = models.DecimalField(
        "Price (FCFA)", max_digits=12, decimal_places=0,
        validators=[MinValueValidator(1)])
    discount_price = models.DecimalField(
        "Discount price (FCFA)", max_digits=12, decimal_places=0,
        null=True, blank=True, validators=[MinValueValidator(1)],
        help_text="Leave empty if there is no discount.")
    stock = models.PositiveIntegerField("Quantity in stock", default=0)
    is_active = models.BooleanField("Visible on the website", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def clean(self):
        if self.discount_price and self.price and self.discount_price >= self.price:
            raise ValidationError(
                {"discount_price": "The discount price must be lower than the price."})

    @cached_property
    def flash_item(self):
        return active_flash_items().filter(product=self).first()

    @property
    def sale_price(self):
        """Price shown next to the crossed-out price, or None if no promotion."""
        flash = self.flash_item
        return flash.flash_price if flash else self.discount_price

    @property
    def current_price(self):
        return self.sale_price or self.price

    @property
    def discount_percent(self):
        sale = self.sale_price
        if sale and self.price:
            return int(round((1 - sale / self.price) * 100))
        return 0

    def __str__(self):
        return self.name


class ProductImage(models.Model):
    product = models.ForeignKey(
        Product, related_name="images", on_delete=models.CASCADE)
    image = models.ImageField(upload_to="products/")
    angle = models.CharField(
        max_length=50, blank=True, help_text="Example: front, side, back")

    def __str__(self):
        return f"{self.product} {self.angle}".strip()


class Comment(models.Model):
    product = models.ForeignKey(
        Product, related_name="comments", on_delete=models.CASCADE)
    author_name = models.CharField("Your name", max_length=100)
    content = models.TextField("Your comment", max_length=1000)
    is_visible = models.BooleanField("Visible on the website", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.author_name} on {self.product}"


class ShopSettings(models.Model):
    whatsapp_number = models.CharField(
        "WhatsApp number", max_length=15,
        validators=[RegexValidator(
            r"^\d{11,15}$",
            "Digits only, with the country code. Example: 237 followed by 9 digits.")],
        help_text="Digits only, with the country code, no + and no spaces.")

    class Meta:
        verbose_name = "Shop settings"
        verbose_name_plural = "Shop settings"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def __str__(self):
        return "Shop settings"


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        DELIVERED = "delivered", "Delivered"
        CANCELLED = "cancelled", "Cancelled"

    customer_name = models.CharField("Name", max_length=100)
    customer_phone = models.CharField("Phone", max_length=30, blank=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, editable=False,
        on_delete=models.SET_NULL, related_name="orders")
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.PENDING)
    stock_taken = models.BooleanField(default=False, editable=False)
    reminder_sent_at = models.DateTimeField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def total(self):
        return sum((item.unit_price or 0) * item.quantity for item in self.items.all())

    @property
    def is_overdue(self):
        """Still pending after 48 hours."""
        return (self.status == self.Status.PENDING
                and self.created_at <= timezone.now() - timedelta(hours=48))

    @transaction.atomic
    def set_status(self, status):
        """Change the status and move the stock only once."""
        order = Order.objects.select_for_update().get(pk=self.pk)
        take = status in (self.Status.CONFIRMED, self.Status.DELIVERED)
        if take != order.stock_taken:
            for item in order.items.all():
                if item.product_id is None:
                    continue
                product = Product.objects.select_for_update().get(pk=item.product_id)
                if take:
                    if product.stock < item.quantity:
                        raise ValidationError(
                            f"Not enough stock for {product.name}: {product.stock} left.")
                    product.stock -= item.quantity
                else:
                    product.stock += item.quantity
                product.save(update_fields=["stock"])
        Order.objects.filter(pk=order.pk).update(status=status, stock_taken=take)

    def __str__(self):
        return f"Order #{self.pk} - {self.customer_name}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name="items", on_delete=models.CASCADE)
    product = models.ForeignKey(Product, null=True, on_delete=models.SET_NULL)
    product_name = models.CharField(max_length=150, blank=True)
    unit_price = models.DecimalField(
        max_digits=12, decimal_places=0, null=True, blank=True)
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])

    def save(self, *args, **kwargs):
        # Keep a copy so that old orders do not change with the product
        if self.product and not self.product_name:
            self.product_name = self.product.name
        if self.product and self.unit_price is None:
            self.unit_price = self.product.current_price
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.quantity} x {self.product_name}"


class FlashSale(models.Model):
    title = models.CharField(max_length=100, default="Black Friday")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    is_active = models.BooleanField("Switched on", default=True)

    class Meta:
        verbose_name = "Black Friday sale"
        verbose_name_plural = "Black Friday sales"
        ordering = ["-starts_at"]

    def clean(self):
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValidationError({"ends_at": "The end must be after the start."})

    def __str__(self):
        return self.title


class FlashSaleItem(models.Model):
    sale = models.ForeignKey(FlashSale, related_name="items", on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    flash_price = models.DecimalField(
        "Black Friday price (FCFA)", max_digits=12, decimal_places=0,
        validators=[MinValueValidator(1)])

    class Meta:
        unique_together = [("sale", "product")]

    def clean(self):
        if self.product_id and self.flash_price and self.flash_price >= self.product.price:
            raise ValidationError(
                {"flash_price": "The Black Friday price must be lower than the normal price."})

    def __str__(self):
        return f"{self.product} - {self.flash_price}"


def active_flash_items():
    """Items of the sale that is switched on and running right now."""
    now = timezone.now()
    return (FlashSaleItem.objects
            .filter(sale__is_active=True, sale__starts_at__lte=now,
                    sale__ends_at__gte=now, product__is_active=True)
            .select_related("product", "sale")
            .prefetch_related("product__images"))


def current_sale():
    now = timezone.now()
    return FlashSale.objects.filter(
        is_active=True, starts_at__lte=now, ends_at__gte=now).first()
