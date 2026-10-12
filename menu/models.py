from django.db import models
from django.utils.text import slugify
from core.models import TimeStampedModel
from restaurants.models import Restaurant


class MenuCategory(TimeStampedModel):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='menu_categories')
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=120, blank=True)
    description = models.TextField(blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['display_order', 'name']
        verbose_name_plural = 'Menu Categories'

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.restaurant.name} - {self.name}"


class MenuItem(TimeStampedModel):
    class DietaryType(models.TextChoices):
        VEG = 'VEG', 'Vegetarian'
        NON_VEG = 'NON_VEG', 'Non-Vegetarian'
        VEGAN = 'VEGAN', 'Vegan'
        EGG = 'EGG', 'Eggitarian'

    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='menu_items')
    category = models.ForeignKey(MenuCategory, on_delete=models.CASCADE, related_name='items')
    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=170, blank=True)
    description = models.TextField()
    image = models.ImageField(upload_to='dishes/', blank=True, null=True)
    
    # Financials
    base_price = models.DecimalField(max_digits=8, decimal_places=2)
    preparation_time_minutes = models.PositiveIntegerField(default=15)
    
    # Attributes
    dietary_type = models.CharField(max_length=10, choices=DietaryType.choices, default=DietaryType.VEG)
    is_available = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    is_chef_special = models.BooleanField(default=False)
    is_spicy = models.BooleanField(default=False)
    is_gluten_free = models.BooleanField(default=False)
    calories = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ['-is_featured', 'name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    @property
    def is_vegetarian(self):
        return self.dietary_type in (self.DietaryType.VEG, self.DietaryType.VEGAN)

    def __str__(self):
        return f"{self.name} (${self.base_price}) @ {self.restaurant.name}"


class MenuVariant(TimeStampedModel):
    item = models.ForeignKey(MenuItem, on_delete=models.CASCADE, related_name='variants')
    name = models.CharField(max_length=80, help_text="e.g. Regular, Large, 500ml")
    price_modifier = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=0.00,
        help_text="Additional price added to item base price"
    )
    is_default = models.BooleanField(default=False)

    class Meta:
        ordering = ['price_modifier', 'name']

    def __str__(self):
        prefix = f"+${self.price_modifier}" if self.price_modifier > 0 else "Base"
        return f"{self.item.name} - {self.name} ({prefix})"


class AddOnGroup(TimeStampedModel):
    item = models.ForeignKey(MenuItem, on_delete=models.CASCADE, related_name='addon_groups')
    name = models.CharField(max_length=100, help_text="e.g. Choose Sauce, Extra Cheese, Add Beverage")
    min_selections = models.PositiveIntegerField(default=0, help_text="0 means optional")
    max_selections = models.PositiveIntegerField(default=1, help_text="Max items customer can pick")
    is_required = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.item.name} -> {self.name}"


class AddOn(TimeStampedModel):
    group = models.ForeignKey(AddOnGroup, on_delete=models.CASCADE, related_name='addons')
    name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=6, decimal_places=2, default=0.00)
    is_available = models.BooleanField(default=True)

    class Meta:
        ordering = ['price', 'name']

    def __str__(self):
        return f"{self.name} (+${self.price})"
