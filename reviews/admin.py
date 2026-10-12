from django.contrib import admin
from reviews.models import Review, FavoriteRestaurant


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('restaurant', 'customer', 'rating', 'moderation_status', 'created_at')
    list_filter = ('rating', 'moderation_status', 'restaurant')
    search_fields = ('comment', 'title', 'customer__username')


@admin.register(FavoriteRestaurant)
class FavoriteRestaurantAdmin(admin.ModelAdmin):
    list_display = ('user', 'restaurant', 'created_at')
