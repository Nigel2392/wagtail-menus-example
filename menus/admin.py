from .models import (
    MenuItem as CoreMenuItem,
    Menu as CoreMenuSetting,
)
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from wagtail.admin.menu import Menu, MenuItem, SubmenuMenuItem
from wagtail.contrib.settings.registry import SettingMenuItem
from wagtail.snippets.views.snippets import SnippetViewSet
from wagtail.snippets.models import register_snippet
from wagtail import hooks

# Register your models here.
class MenuItemAdmin(SnippetViewSet):
    menu = Menu(
        register_hook_name="register_site_settings_menu",
        construct_hook_name="construct_site_settings_menu",
    )

    model = CoreMenuItem
    menu_label = "Menu Items"
    menu_icon = "menu-button-wide-fill"
    menu_order = 100
    add_to_settings_menu = False
    exclude_from_explorer = False
    list_display = ("tree_innertext", "icon_display", 'locale_text', "page_text", "url", "weight", "parent")
    search_fields = ("tree_innertext", "page", "url", "weight")

    def get_queryset(self, request):
        return CoreMenuItem.objects.tree_order(
            priority_order_by=("__tree.tree_path", "__tree.tree_ordering", "weight",)
        )

    def get_menu_item(self, order=None):
        @hooks.register("register_site_settings_menu")
        def menu_settings():
            return SettingMenuItem(model=CoreMenuSetting, icon="three-dots-vertical")
        
        @hooks.register("register_site_settings_menu")
        def menu_items():
            return MenuItem(
                label=_("Menu Items"),
                url=reverse(self.get_url_name("index")),
                order=950,
                icon_name="list-ul",
                permissions=[
                    "site_settings.view_menuitem",
                ],
            )

        return SubmenuMenuItem(
            label=_("Menus"),
            permissions=[
                "site_settings.view_menuitem",
                "site_settings.view_menu",
            ],
            menu=self.menu,
            icon_name=self.menu_icon,
            order=order or self.menu_order,
        )


register_snippet(CoreMenuItem, MenuItemAdmin)
