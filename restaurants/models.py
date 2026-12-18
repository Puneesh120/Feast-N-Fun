from django.db import models
from django.utils.text import slugify
from core.models import TimeStampedModel
from accounts.models import User
import datetime


class Cuisine(TimeStampedModel):
    name = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=70, unique=True, blank=True)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to='cuisines/', blank=True, null=True)

    class Meta:
        ordering = ['name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Restaurant(TimeStampedModel):
    class PriceTier(models.TextChoices):
        AFFORDABLE = '₹', '₹ (Budget-friendly / Pocket-friendly)'
        MODERATE = '₹₹', '₹₹ (Casual dining / Mid-range)'
        PREMIUM = '₹₹₹', '₹₹₹ (Premium dining / Fine casual)'
        LUXURY = '₹₹₹₹', '₹₹₹₹ (Gourmet / High-end)'

    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=170, unique=True, blank=True)
    tagline = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    logo = models.ImageField(upload_to='restaurants/logos/', blank=True, null=True)
    cover_image = models.ImageField(upload_to='restaurants/covers/', blank=True, null=True)
    
    # Contact & Location
    phone_number = models.CharField(max_length=25, blank=True)
    email = models.EmailField(blank=True)
    street_address = models.CharField(max_length=255)
    city = models.CharField(max_length=100, default='Bengaluru')
    state = models.CharField(max_length=100, default='Karnataka')
    postal_code = models.CharField(max_length=20, default='560038')
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    # Classifications
    cuisines = models.ManyToManyField(Cuisine, related_name='restaurants', blank=True)
    price_tier = models.CharField(max_length=10, choices=PriceTier.choices, default=PriceTier.MODERATE)
    
    # Financials & Service specs
    estimated_delivery_min = models.PositiveIntegerField(default=25, help_text="Minimum estimated delivery time in minutes")
    estimated_delivery_max = models.PositiveIntegerField(default=40, help_text="Maximum estimated delivery time in minutes")
    minimum_order_amount = models.DecimalField(max_digits=8, decimal_places=2, default=99.00)
    base_delivery_fee = models.DecimalField(max_digits=6, decimal_places=2, default=35.00)
    packaging_fee = models.DecimalField(max_digits=6, decimal_places=2, default=15.00)
    commission_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=15.00, help_text="Platform commission %")

    # Status & Metrics
    is_active = models.BooleanField(default=True, help_text="Platform visibility status")
    is_accepting_orders = models.BooleanField(default=True, help_text="Live kitchen order acceptance switch")
    is_featured = models.BooleanField(default=False)
    average_rating = models.DecimalField(max_digits=3, decimal_places=2, default=4.80)
    total_reviews = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['-is_featured', '-average_rating', 'name']

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1
            while Restaurant.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def is_currently_open(self):
        if not self.is_active or not self.is_accepting_orders:
            return False
        now = datetime.datetime.now()
        day_of_week = now.weekday()
        current_time = now.time()
        operating_window = self.hours.filter(day_of_week=day_of_week, is_closed=False).first()
        if not operating_window:
            return True  # Default open if no explicit hours configured
        return operating_window.opening_time <= current_time <= operating_window.closing_time

    @property
    def delivery_estimate_display(self):
        return f"{self.estimated_delivery_min}–{self.estimated_delivery_max} mins"

    def __str__(self):
        return self.name


class RestaurantHours(TimeStampedModel):
    DAYS = [
        (0, 'Monday'),
        (1, 'Tuesday'),
        (2, 'Wednesday'),
        (3, 'Thursday'),
        (4, 'Friday'),
        (5, 'Saturday'),
        (6, 'Sunday'),
    ]
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='hours')
    day_of_week = models.IntegerField(choices=DAYS)
    opening_time = models.TimeField(default=datetime.time(10, 0))
    closing_time = models.TimeField(default=datetime.time(22, 0))
    is_closed = models.BooleanField(default=False)

    class Meta:
        unique_together = ('restaurant', 'day_of_week')
        ordering = ['day_of_week']

    def __str__(self):
        day_name = dict(self.DAYS).get(self.day_of_week, '')
        if self.is_closed:
            return f"{self.restaurant.name}: {day_name} (Closed)"
        return f"{self.restaurant.name}: {day_name} ({self.opening_time.strftime('%H:%M')} - {self.closing_time.strftime('%H:%M')})"


class RestaurantStaff(TimeStampedModel):
    class Role(models.TextChoices):
        OWNER = 'OWNER', 'Owner'
        MANAGER = 'MANAGER', 'General Manager'
        CHEF = 'CHEF', 'Head Chef / Kitchen Staff'

    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='staff_members')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='restaurant_associations')
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.MANAGER)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ('restaurant', 'user')

    def __str__(self):
        return f"{self.user.username} @ {self.restaurant.name} ({self.get_role_display()})"
