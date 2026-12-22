from django.apps import AppConfig
from django.db import connections
from django.db.models.signals import post_migrate

CATEGORIES = [
    ("Interior paint", "interior", "Walls, ceilings and woodwork inside your home."),
    ("Exterior paint", "exterior", "Paint for facades, gates and outdoor surfaces."),
]


def create_categories(sender, using="default", **kwargs):
    from .models import Category
    if Category._meta.db_table not in connections[using].introspection.table_names():
        return
    for name, slug, description in CATEGORIES:
        Category.objects.using(using).get_or_create(
            slug=slug, defaults={"name": name, "description": description})


class ShopConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'shop'

    def ready(self):
        post_migrate.connect(create_categories, sender=self)
