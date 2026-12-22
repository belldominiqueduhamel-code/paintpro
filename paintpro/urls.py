from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from shop import views
from shop.forms import LoginForm

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home, name='home'),
    path('accounts/register/', views.register, name='register'),
    path('accounts/login/', auth_views.LoginView.as_view(
        template_name='shop/login.html', authentication_form=LoginForm,
        redirect_authenticated_user=True,
        next_page='home'), name='login'),
    path('accounts/logout/', auth_views.LogoutView.as_view(next_page='home'), name='logout'),
    path('accounts/orders/', views.my_orders, name='my_orders'),
    path('category/<slug:slug>/', views.category, name='category'),
    path('search/', views.search, name='search'),
    path('black-friday/', views.black_friday, name='black_friday'),
    path('product/<int:pk>/', views.product_detail, name='product'),
    path('product/<int:pk>/order/', views.order_product, name='order'),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
