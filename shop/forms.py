from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import Comment


class BootstrapMixin:
    """Gives every field the Bootstrap look."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")


class OrderForm(BootstrapMixin, forms.Form):
    customer_name = forms.CharField(label="Your name", max_length=100)
    customer_phone = forms.CharField(label="Your phone (optional)", max_length=30, required=False)
    quantity = forms.IntegerField(label="Quantity", min_value=1, initial=1)

    def __init__(self, *args, product, **kwargs):
        super().__init__(*args, **kwargs)
        self.product = product

    def clean_quantity(self):
        quantity = self.cleaned_data["quantity"]
        if quantity > self.product.stock:
            raise forms.ValidationError(f"Only {self.product.stock} left in stock.")
        return quantity


class CommentForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Comment
        fields = ["author_name", "content"]
        widgets = {"content": forms.Textarea(attrs={"rows": 4})}


class RegisterForm(BootstrapMixin, UserCreationForm):
    email = forms.EmailField(label="Email", required=True)

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].strip()
        if get_user_model().objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email


class LoginForm(BootstrapMixin, AuthenticationForm):
    pass
