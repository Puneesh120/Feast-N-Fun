from django.contrib import admin
from menu.models import MenuCategory, MenuItem, MenuVariant, AddOnGroup, AddOn


class MenuVariantInline(admin.TabularInline):
    model = MenuVariant
    extra = 1


class AddOnInline(admin.TabularInline):
    model = AddOn
    extra = 2


@admin.register(MenuCategory)
class MenuCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'restaurant', 'display_order', 'is_active')
    list_filter = ('restaurant', 'is_active')


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = ('name', 'restaurant', 'category', 'base_price', 'dietary_type', 'is_available', 'is_featured')
    list_filter = ('restaurant', 'dietary_type', 'is_available', 'is_featured')
    search_fields = ('name', 'description')
    inlines = [MenuVariantInline]


@admin.register(AddOnGroup)
class AddOnGroupAdmin(admin.ModelAdmin):
    list_display = ('name', 'item', 'max_selections', 'is_required')
    inlines = [AddOnInline]
