from django.contrib.auth.models import User
from django.test import TestCase

from datetime import timedelta
from io import StringIO

from django.core import mail
from django.core.management import call_command
from django.utils import timezone

from .models import (Category, FlashSale, FlashSaleItem, Order, OrderItem,
                     Product, ShopSettings)


class AccountTests(TestCase):
    def setUp(self):
        self.p = Product.objects.create(name="Sweethome", description="d", price=45000, stock=22)
        ShopSettings.objects.create(whatsapp_number="237600000000")

    def register(self, **kw):
        d = {"username": "awa", "email": "awa@x.com", "password1": "Str0ng-pass-93", "password2": "Str0ng-pass-93"}
        d.update(kw)
        return self.client.post("/accounts/register/", d)

    def test_register_logs_in_and_is_not_staff(self):
        r = self.register()
        self.assertRedirects(r, "/")
        u = User.objects.get(username="awa")
        self.assertFalse(u.is_staff or u.is_superuser)
        self.assertContains(self.client.get("/"), "Hi, awa")

    def test_email_unique_and_required(self):
        self.register()
        self.client.logout()
        r = self.register(username="bob")
        self.assertContains(r, "already exists"); self.assertEqual(User.objects.count(), 1)
        r = self.register(username="eve", email="")
        self.assertEqual(User.objects.count(), 1)
        r = self.register(username="eve", email="e@x.com", password2="different")
        self.assertEqual(User.objects.count(), 1)

    def test_login_logout(self):
        User.objects.create_user("awa", "a@x.com", "Str0ng-pass-93")
        r = self.client.post("/accounts/login/", {"username": "awa", "password": "Str0ng-pass-93"})
        self.assertRedirects(r, "/")
        self.client.post("/accounts/logout/")
        self.assertContains(self.client.get("/"), "Log in")
        r = self.client.post("/accounts/login/", {"username": "awa", "password": "nope"})
        self.assertContains(r, "correct username and password")

    def test_login_next(self):
        User.objects.create_user("awa", "a@x.com", "Str0ng-pass-93")
        r = self.client.post("/accounts/login/?next=/accounts/orders/",
                             {"username": "awa", "password": "Str0ng-pass-93", "next": "/accounts/orders/"})
        self.assertRedirects(r, "/accounts/orders/")

    def test_guest_can_still_order(self):
        r = self.client.post(f"/product/{self.p.pk}/order/", {"customer_name": "Guest", "quantity": 1})
        self.assertIn("wa.me/237600000000", r["Location"])
        self.assertIsNone(Order.objects.get().user)
        self.assertContains(self.client.get(f"/product/{self.p.pk}/"), "without an account")

    def test_member_order_is_linked_and_prefilled(self):
        self.register()
        page = self.client.get(f"/product/{self.p.pk}/")
        self.assertContains(page, 'value="awa"')
        self.client.post(f"/product/{self.p.pk}/order/", {"customer_name": "awa", "quantity": 2})
        self.assertEqual(Order.objects.get().user.username, "awa")
        self.assertContains(self.client.get("/accounts/orders/"), "2 x Sweethome")

    def test_my_orders_private(self):
        r = self.client.get("/accounts/orders/")
        self.assertRedirects(r, "/accounts/login/?next=/accounts/orders/")
        self.register()
        self.client.post(f"/product/{self.p.pk}/order/", {"customer_name": "awa", "quantity": 1})
        self.client.logout()
        self.register(username="bob", email="bob@x.com")
        self.assertContains(self.client.get("/accounts/orders/"), "no order yet")

    def test_customer_cannot_open_admin(self):
        self.register()
        r = self.client.get("/admin/")
        self.assertEqual(r.status_code, 302); self.assertIn("/admin/login/", r["Location"])

    def test_admin_still_works(self):
        User.objects.create_superuser("boss", "b@x.com", "x"); self.client.login(username="boss", password="x")
        self.client.post(f"/product/{self.p.pk}/order/", {"customer_name": "G", "quantity": 1})
        for u in ["/admin/", "/admin/shop/order/", "/admin/auth/user/", "/"]:
            self.assertEqual(self.client.get(u).status_code, 200, u)
        self.assertContains(self.client.get("/"), "Admin</a>")


class CategoryTests(TestCase):
    def setUp(self):
        self.int = Category.objects.get(slug="interior")
        self.ext = Category.objects.get(slug="exterior")
        self.a = Product.objects.create(name="Velvet Inside", description="d", price=20000, stock=5, category=self.int)
        self.b = Product.objects.create(name="Rock Facade", description="d", price=30000, stock=5, category=self.ext)
        self.c = Product.objects.create(name="Old Loose", description="d", price=10000, stock=5)

    def test_two_categories_exist(self):
        self.assertEqual(Category.objects.count(), 2)

    def test_category_pages_split_products(self):
        r = self.client.get("/category/interior/")
        self.assertContains(r, "Velvet Inside"); self.assertNotContains(r, "Rock Facade")
        r = self.client.get("/category/exterior/")
        self.assertContains(r, "Rock Facade"); self.assertNotContains(r, "Velvet Inside")
        self.assertEqual(self.client.get("/category/nope/").status_code, 404)

    def test_home_shows_both_and_uncategorised(self):
        r = self.client.get("/")
        for t in ["Interior paint", "Exterior paint", "Velvet Inside", "Rock Facade", "More products", "Old Loose"]:
            self.assertContains(r, t)

    def test_search(self):
        self.assertContains(self.client.get("/search/?q=velvet"), "Velvet Inside")
        self.assertNotContains(self.client.get("/search/?q=velvet"), "Rock Facade")
        self.assertContains(self.client.get("/search/?q=zzz"), "No product found")

    def test_discount_badge_and_old_price(self):
        self.a.discount_price = 15000; self.a.save()
        r = self.client.get("/category/interior/")
        self.assertContains(r, "-25%"); self.assertContains(r, "20,000 FCFA"); self.assertContains(r, "15,000 FCFA")

    def test_all_pages_render(self):
        for u in ["/", "/black-friday/", "/accounts/login/", "/accounts/register/",
                  f"/product/{self.a.pk}/", f"/product/{self.c.pk}/", "/search/"]:
            self.assertEqual(self.client.get(u).status_code, 200, u)


class FlashAndStockTests(TestCase):
    def setUp(self):
        self.p = Product.objects.create(name="Sweethome", description="d", price=45000, stock=22)
        ShopSettings.objects.create(whatsapp_number="237600000000")

    def sale(self, start=-1, end=1, on=True):
        now = timezone.now()
        s = FlashSale.objects.create(starts_at=now + timedelta(days=start), ends_at=now + timedelta(days=end), is_active=on)
        FlashSaleItem.objects.create(sale=s, product=self.p, flash_price=30000)
        return s

    def test_black_friday_empty_then_filled(self):
        self.assertContains(self.client.get("/black-friday/"), "no item on the Black Friday list")
        self.sale()
        r = self.client.get("/black-friday/")
        self.assertContains(r, "Sweethome"); self.assertContains(r, "30,000 FCFA"); self.assertContains(r, "45,000 FCFA")
        self.assertNotContains(r, "no item on the Black Friday list")
        self.assertContains(self.client.get("/"), "1 deal at")

    def test_inactive_or_ended_sale_hidden(self):
        self.sale(on=False); self.sale(start=-5, end=-2)
        self.assertContains(self.client.get("/black-friday/"), "no item on the Black Friday list")

    def test_order_uses_flash_price_and_stock_flow(self):
        self.sale()
        r = self.client.post(f"/product/{self.p.pk}/order/", {"customer_name": "G", "quantity": 2})
        self.assertIn("30%2C000", r["Location"])
        o = Order.objects.get(); self.assertEqual(o.total, 60000)
        self.p.refresh_from_db(); self.assertEqual(self.p.stock, 22)
        o.set_status(Order.Status.CONFIRMED); self.p.refresh_from_db(); self.assertEqual(self.p.stock, 20)
        o.set_status(Order.Status.CANCELLED); self.p.refresh_from_db(); self.assertEqual(self.p.stock, 22)

    def test_quantity_above_stock_refused(self):
        self.client.post(f"/product/{self.p.pk}/order/", {"customer_name": "G", "quantity": 99})
        self.assertEqual(Order.objects.count(), 0)

    def test_comments(self):
        self.client.post(f"/product/{self.p.pk}/", {"author_name": "Zed", "content": "Great paint"})
        self.assertContains(self.client.get(f"/product/{self.p.pk}/"), "Great paint")


class ReminderTests(TestCase):
    def setUp(self):
        self.p = Product.objects.create(name="Sweethome", description="d", price=45000, stock=22)

    def make(self, hours):
        o = Order.objects.create(customer_name="C")
        OrderItem.objects.create(order=o, product=self.p, quantity=1)
        Order.objects.filter(pk=o.pk).update(created_at=timezone.now() - timedelta(hours=hours))
        return o

    def test_only_old_pending_and_only_once(self):
        old, new = self.make(50), self.make(5)
        out = StringIO(); call_command("notify_pending_orders", stdout=out)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(f"#{old.pk}", mail.outbox[0].body); self.assertNotIn(f"#{new.pk}", mail.outbox[0].body)
        call_command("notify_pending_orders", stdout=out)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("No pending order", out.getvalue())

    def test_confirmed_not_reported(self):
        o = self.make(60); o.set_status(Order.Status.CONFIRMED)
        call_command("notify_pending_orders", stdout=StringIO())
        self.assertEqual(len(mail.outbox), 0)
