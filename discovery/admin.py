from django.contrib import admin
from discovery.models import FoodCollection, SearchHistory


@admin.register(FoodCollection)
class FoodCollectionAdmin(admin.ModelAdmin):
    list_display = ('title', 'slug', 'badge_label', 'display_order', 'is_active')
    prepopulated_fields = {'slug': ('title',)}


@admin.register(SearchHistory)
class SearchHistoryAdmin(admin.ModelAdmin):
    list_display = ('query_text', 'user', 'results_count', 'created_at')
    readonly_fields = ('created_at',)
