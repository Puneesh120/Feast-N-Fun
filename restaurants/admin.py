from django.contrib import admin
from restaurants.models import Cuisine, Restaurant, RestaurantHours, RestaurantStaff


@admin.register(Cuisine)
class CuisineAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}


class RestaurantHoursInline(admin.TabularInline):
    model = RestaurantHours
    extra = 7


class RestaurantStaffInline(admin.TabularInline):
    model = RestaurantStaff
    extra = 1


@admin.register(Restaurant)
class RestaurantAdmin(admin.ModelAdmin):
    list_display = ('name', 'price_tier', 'average_rating', 'is_active', 'is_accepting_orders', 'is_featured')
    list_filter = ('price_tier', 'is_active', 'is_accepting_orders', 'is_featured')
    search_fields = ('name', 'description', 'city')
    prepopulated_fields = {'slug': ('name',)}
    inlines = [RestaurantHoursInline, RestaurantStaffInline]
