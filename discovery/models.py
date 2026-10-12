from django.db import models
from django.utils.text import slugify
from core.models import TimeStampedModel
from restaurants.models import Restaurant
from accounts.models import User


class FoodCollection(TimeStampedModel):
    title = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    subtitle = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    banner_image = models.ImageField(upload_to='collections/', blank=True, null=True)
    badge_label = models.CharField(max_length=50, blank=True, help_text="e.g. 'Curated', 'Quick', 'Top Rated'")
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    restaurants = models.ManyToManyField(Restaurant, related_name='curated_collections', blank=True)

    class Meta:
        ordering = ['display_order', 'title']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class SearchHistory(TimeStampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='search_history', null=True, blank=True)
    session_key = models.CharField(max_length=64, blank=True)
    query_text = models.CharField(max_length=200)
    results_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = 'Search Histories'

    def __str__(self):
        return f"'{self.query_text}' ({self.results_count} results)"
