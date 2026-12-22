from urllib.parse import quote

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import CommentForm, OrderForm, RegisterForm
from .models import (Category, Order, OrderItem, Product, ShopSettings,
                     active_flash_items, current_sale)


def _products():
    return (Product.objects.filter(is_active=True)
            .select_related("category").prefetch_related("images"))


def home(request):
    categories = list(Category.objects.all())
    return render(request, "shop/home.html", {
        "categories": categories,
        "sections": [(c, _products().filter(category=c)[:4]) for c in categories],
        "uncategorised": _products().filter(category__isnull=True)[:8],
        "sale": current_sale(),
        "sale_count": active_flash_items().count(),
    })


def category(request, slug):
    cat = get_object_or_404(Category, slug=slug)
    return render(request, "shop/catalogue.html", {
        "title": cat.name, "subtitle": cat.description, "category": cat,
        "products": _products().filter(category=cat)})


def search(request):
    query = request.GET.get("q", "").strip()
    products = _products()
    if query:
        products = products.filter(name__icontains=query)
    return render(request, "shop/catalogue.html", {
        "title": f"Results for \u201c{query}\u201d" if query else "All products",
        "products": products, "query": query})


def black_friday(request):
    items = active_flash_items()
    return render(request, "shop/blackfriday.html", {
        "items": items, "sale": current_sale()})


def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk, is_active=True)
    name = request.user.get_username() if request.user.is_authenticated else ""
    form = CommentForm(request.POST or None, initial={"author_name": name})
    if request.method == "POST" and form.is_valid():
        comment = form.save(commit=False)
        comment.product = product
        comment.save()
        return redirect("product", pk=product.pk)
    return render(request, "shop/product.html", {
        "product": product,
        "form": form,
        "order_form": OrderForm(product=product, initial={"customer_name": name}),
        "can_order": product.stock > 0 and ShopSettings.objects.exists(),
        "comments": product.comments.filter(is_visible=True),
    })


@require_POST
def order_product(request, pk):
    product = get_object_or_404(Product, pk=pk, is_active=True)
    shop = ShopSettings.objects.first()
    form = OrderForm(request.POST, product=product)
    if shop is None:
        messages.error(request, "Ordering is not available yet.")
        return redirect("product", pk=pk)
    if not form.is_valid():
        for errors in form.errors.values():
            messages.error(request, errors[0])
        return redirect("product", pk=pk)

    data = form.cleaned_data
    with transaction.atomic():
        order = Order.objects.create(
            customer_name=data["customer_name"], customer_phone=data["customer_phone"],
            user=request.user if request.user.is_authenticated else None)
        item = OrderItem.objects.create(
            order=order, product=product, quantity=data["quantity"])

    text = (
        "Hello PaintPro, I want to order:\n"
        f"Product: {item.product_name}\n"
        f"Price: {int(item.unit_price):,} FCFA\n"
        f"Quantity: {item.quantity}\n"
        f"Total: {int(item.unit_price) * item.quantity:,} FCFA\n"
        f"Name: {order.customer_name}\n"
        f"Order number: {order.pk}"
    )
    return redirect(f"https://wa.me/{shop.whatsapp_number}?text={quote(text)}")


def register(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()  # a customer: never staff, no access to the admin
        login(request, user)
        messages.success(request, "Your account is ready.")
        return redirect("home")
    return render(request, "shop/register.html", {"form": form})


@login_required(login_url="login")
def my_orders(request):
    orders = request.user.orders.prefetch_related("items")
    return render(request, "shop/my_orders.html", {"orders": orders})
