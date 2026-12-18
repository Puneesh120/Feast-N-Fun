from django.contrib.auth.models import AbstractUser
from django.db import models
from core.models import TimeStampedModel


class User(AbstractUser):
    """
    Custom user model supporting distinct roles for Savorly platform.
    """
    class Role(models.TextChoices):
        CUSTOMER = 'CUSTOMER', 'Customer'
        RESTAURANT_STAFF = 'RESTAURANT_STAFF', 'Restaurant Staff'
        DELIVERY_PARTNER = 'DELIVERY_PARTNER', 'Delivery Partner'
        ADMIN = 'ADMIN', 'Platform Administrator'

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.CUSTOMER,
        db_index=True,
        help_text="Primary platform role determining permissions and portal access."
    )
    email = models.EmailField(unique=True, verbose_name="Email Address")
    phone_number = models.CharField(max_length=20, blank=True, null=True, verbose_name="Phone Number")
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)

    REQUIRED_FIELDS = ['email']

    def is_customer(self):
        return self.role == self.Role.CUSTOMER

    def is_restaurant_staff(self):
        return self.role == self.Role.RESTAURANT_STAFF

    def is_delivery_partner(self):
        return self.role == self.Role.DELIVERY_PARTNER

    def is_admin_role(self):
        return self.role == self.Role.ADMIN or self.is_staff or self.is_superuser

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"


class CustomerProfile(TimeStampedModel):
    """
    Additional preferences and metadata for customer accounts.
    """
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='customer_profile')
    dietary_preferences = models.CharField(max_length=100, blank=True, help_text="e.g. Vegetarian, Vegan, Halal")
    notify_by_email = models.BooleanField(default=True)
    notify_by_sms = models.BooleanField(default=False)

    def __str__(self):
        return f"Customer Profile: {self.user.username}"


class DeliveryPartnerProfile(TimeStampedModel):
    """
    Operational details for courier partners.
    """
    class VehicleType(models.TextChoices):
        BICYCLE = 'BICYCLE', 'Bicycle'
        SCOOTER = 'SCOOTER', 'Electric Scooter / Moped'
        MOTORCYCLE = 'MOTORCYCLE', 'Motorcycle'
        CAR = 'CAR', 'Car'

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='delivery_profile')
    vehicle_type = models.CharField(max_length=20, choices=VehicleType.choices, default=VehicleType.SCOOTER)
    vehicle_number = models.CharField(max_length=50, blank=True)
    license_number = models.CharField(max_length=50, blank=True)
    is_approved = models.BooleanField(default=False, help_text="Approved by platform operator to take orders")
    is_available = models.BooleanField(default=True, help_text="Currently on duty and taking delivery requests")
    current_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    current_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    total_deliveries = models.PositiveIntegerField(default=0)
    rating = models.DecimalField(max_digits=3, decimal_places=2, default=5.00)

    def __str__(self):
        status = "Approved" if self.is_approved else "Pending Approval"
        return f"Delivery Partner: {self.user.username} ({status})"


class SavedAddress(TimeStampedModel):
    """
    Customer delivery addresses.
    """
    class Label(models.TextChoices):
        HOME = 'HOME', 'Home'
        WORK = 'WORK', 'Work'
        OTHER = 'OTHER', 'Other'

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='saved_addresses')
    label = models.CharField(max_length=15, choices=Label.choices, default=Label.HOME)
    recipient_name = models.CharField(max_length=120)
    phone_number = models.CharField(max_length=20)
    street_address = models.CharField(max_length=255)
    landmark = models.CharField(max_length=150, blank=True)
    city = models.CharField(max_length=100, default='Bengaluru')
    state = models.CharField(max_length=100, default='Karnataka')
    postal_code = models.CharField(max_length=20)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    delivery_instructions = models.TextField(blank=True, help_text="Gate codes, ring bell instructions, etc.")
    is_default = models.BooleanField(default=False)

    class Meta:
        ordering = ['-is_default', '-created_at']

    def save(self, *args, **kwargs):
        if self.is_default:
            SavedAddress.objects.filter(user=self.user, is_default=True).exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.get_label_display()} - {self.street_address}, {self.city}"
