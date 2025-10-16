from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils.safestring import mark_safe
from django.core.exceptions import ValidationError
from django.core.cache import cache

from tree_queries.fields import TreeNodeForeignKey
from tree_queries.query import TreeQuerySet

from modelcluster.fields import ParentalKey
from modelcluster.models import ClusterableModel

from wagtail.models import Orderable
from wagtail.images import get_image_model
from wagtail.models import Page
from wagtail.contrib.settings.models import BaseGenericSetting, register_setting
from wagtail.admin.panels import (
    FieldPanel,
    FieldRowPanel,
    InlinePanel,
    MultiFieldPanel,
    ObjectList,
    TabbedInterface,
)

def get_default_menu():
    return Menu.load()

class InlineTreeNodeForeignKey(ParentalKey, TreeNodeForeignKey):
    pass

class InlineTreeQuerySet(TreeQuerySet):
    def tree_order(self, *order_by, priority_order_by=("__tree.tree_path", "__tree.tree_ordering",)):
        return self.with_tree_fields().extra(
            order_by=[*priority_order_by, *order_by]
        )

class InlineTreeNode(Orderable, ClusterableModel):
    parent = InlineTreeNodeForeignKey(
        "self",
        blank=True,
        null=True,
        on_delete=models.CASCADE,
        verbose_name=_("parent"),
        related_name="children",
    )

    objects = InlineTreeQuerySet.as_manager()

    class Meta:
        abstract = True

    def tree_innertext(self):
        buf = []
        for i in range(self.tree_depth):
            if i == self.tree_depth - 1:
                buf.append("&nbsp;&nbsp;&nbsp;&gt;&nbsp;&nbsp;")
            else:
                buf.append("&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;")
        buf.append(str(self))
        return mark_safe("".join(buf))

    def ancestors(self, **kwargs):
        """
        Returns all ancestors of the current node

        See ``TreeQuerySet.ancestors`` for details and optional arguments.
        """
        return self.__class__._default_manager.ancestors(self, **kwargs)

    def descendants(self, **kwargs):
        """
        Returns all descendants of the current node

        See ``TreeQuerySet.descendants`` for details and optional arguments.
        """
        return self.__class__._default_manager.descendants(self, **kwargs)

    def clean(self):
        """
        Raises a validation error if saving this instance would result in loops
        in the tree structure
        """
        super().clean()
        if (
            self.parent_id
            and self.pk
            and (
                self.__class__._default_manager.ancestors(
                    self.parent_id, include_self=True
                )
                .filter(pk=self.pk)
                .exists()
            )
        ):
            raise ValidationError(_("A node cannot be made a descendant of itself."))


class MenuItemQuerySet(InlineTreeQuerySet):
    def visible(self):
        return self.filter(is_visible=True)
    
    def parents(self):
        return self.filter(parent=None)

    def base_queryset(self):
        if self.model.prefetch_related:
            self = self.prefetch_related(*self.model.prefetch_related)
        if self.model.select_related:
            self = self.select_related(*self.model.select_related)
        self = self.annotate(
            children_count=models.Count("children", distinct=True)
        )
        return self.order_by("weight", "pk")
    
    def all(self):
        return self.base_queryset()
        
class MenuItemManager(models.Manager):
    pass

Image = get_image_model()
    
class MenuItem(InlineTreeNode):
    """

        Menu item model.

    """

    objects: MenuItemQuerySet = MenuItemManager.from_queryset(MenuItemQuerySet)()

    select_related = ["page", "parent", "icon"]
    prefetch_related = [
        "children", 
        "children__page", 
        "icon__renditions",
    ]
    sort_order_field = "weight"

    menu = ParentalKey("Menu", on_delete=models.CASCADE, related_name="items", default=get_default_menu)
    weight = models.IntegerField(default=0)
    icon = models.ForeignKey(Image, on_delete=models.SET_NULL, blank=True, null=True)
    text = models.CharField(max_length=255, blank=True, null=True)
    page = models.ForeignKey(Page, on_delete=models.CASCADE, blank=True, null=True)
    url = models.CharField(max_length=255, blank=True, null=True)
    query_params = models.CharField(max_length=255, blank=True, null=True)
    is_htmx = models.BooleanField(default=True)
    is_visible = models.BooleanField(default=True)

    link_panel = [
        FieldPanel("icon"),
        FieldPanel("text"),
        FieldRowPanel([
            FieldPanel("page"),
            FieldPanel("url"),
        ]),
        FieldPanel("weight"),
        FieldPanel("query_params"),
    ]

    options_panel = [
        FieldPanel("parent"),
        FieldRowPanel([
            FieldPanel("is_htmx", help_text=_("Load page with HTMX")),
            FieldPanel("is_visible", help_text=_("Show this menu item")),
        ], heading=_("Options")),
    ]

    submenu_panel = [
        InlinePanel("children", label=_("Submenu Items"), panels=[
            MultiFieldPanel([
                MultiFieldPanel([
                    FieldPanel("text"),
                    FieldRowPanel([
                        FieldPanel("page"),
                        FieldPanel("url"),
                    ]),
                    FieldPanel("weight", read_only=True),
                    FieldPanel("query_params"),
                ], help_text=_("Use the arrow buttons to order inside this panel."), classname="collapsible collapsed"),
            ], heading=_("Link")),
            MultiFieldPanel(options_panel, heading=_("Options"), classname="collapsible collapsed"),
        ])
    ]

    edit_handler = TabbedInterface([
        ObjectList(link_panel, heading=_("Link")),
        ObjectList(options_panel, heading=_("Options")),
        ObjectList(submenu_panel, heading=_("Submenu")),
    ])

    class Meta:
        ordering = ["weight", "pk"]
        verbose_name = _("Menu Item")
        verbose_name_plural = _("Menu Items")

    def locale_text(self):
        return self.locale.language_code
    locale_text.short_description = _("Locale")

    def icon_display(self):
        if self.icon:
            rendition = self.icon.get_rendition("fill-150x150")
            return mark_safe(f'<img src="{rendition.url}" style="max-width: 25px; max-height: 25px;" />')
        return ""
    icon_display.short_description = _("Icon")
    
    def page_text(self):
        if self.page:
            return f"{self.page.title} ({self.page.locale})"
        return ""
    page_text.short_description = _("Page")

    def __str__(self):
        if self.text:
            return self.text
        elif self.page:
            return self.page.title
        elif self.url:
            return self.url
        return "Menu Item"
    
    def save(self, *args, **kwargs):
        if not self.page and not self.url:
            self.url = "#"
        super().save(*args, **kwargs)

    @property
    def innertext(self):
        if self.text:
            return self.text
        elif self.page:
            return self.page.title
        elif self.url:
            return self.url
        return "Menu Item"
        
    @classmethod
    def create_for_page(cls, page: Page, menu=None):
        if page.show_in_menus:
            menu = menu or get_default_menu()
            parent = page.get_parent()
            if parent.show_in_menus:
                parent = MenuItem.objects.filter(page=parent, menu=menu).first()
            else:
                parent = None

            item = cls(menu=menu, page=page, text=page.title, parent=parent, locale=page.locale)
            is_htmx = getattr(page, "is_htmx", None)
            if is_htmx is not None:
                item.is_htmx = page.is_htmx
                
            item.save()
            return item
        return None
    
    def save(self, *args, **kwargs):
        if self.page:
            disallow_htmx = getattr(self.page, "disallow_htmx", None)
            if disallow_htmx is not None and disallow_htmx:
                self.is_htmx = False
        super().save(*args, **kwargs)
    
class MenuQuerySet(models.QuerySet):
    def filter(self, *args, **kwargs):
        self.model: Menu
        self = super().filter(*args, **kwargs)
        if self.model.prefetch_related:
            self = self.prefetch_related(*self.model.prefetch_related)
        if self.model.select_related:
            self = self.select_related(*self.model.select_related)
        return self
    
    def all(self):
        self = super().all()
        if self.model.prefetch_related:
            self = self.prefetch_related(*self.model.prefetch_related)
        if self.model.select_related:
            self = self.select_related(*self.model.select_related)
        return self

def children_panels(max_depth=1, depth=0, attr_name="children"):
    if depth >= max_depth:
        return []
    return [
        InlinePanel(attr_name, label=_("Menu Items"), panels=[
            MultiFieldPanel([
                MultiFieldPanel([
                    FieldPanel("text"),
                    FieldRowPanel([
                        FieldPanel("page"),
                        FieldPanel("url"),
                    ]),
                    FieldPanel("weight", read_only=True),
                    FieldPanel("query_params"),
                ], help_text=_("Use the arrow buttons to order inside this panel."), classname="collapsible collapsed"),
            ], heading=_("Link")),
            MultiFieldPanel(MenuItem.options_panel, heading=_("Options"), classname="collapsible collapsed"),
            *children_panels(max_depth=max_depth, depth=depth+1),
        ])
    ]

    
@register_setting(order=940, icon="list-ul")
class Menu(ClusterableModel, BaseGenericSetting):
    """
        
        Menu settings.
    
    """

    prefetch_related = ["items"]

    name = models.CharField(max_length=255, default="Main Menu")
    content_panels = [
        FieldPanel("name"),
        *children_panels(max_depth=3, attr_name="items"),
    ]

    edit_handler = TabbedInterface([
        ObjectList(content_panels, heading=_("Content")),
    ])

    class Meta:
        verbose_name = _("Menu")
        verbose_name_plural = _("Menus")

    @property
    def max_depth(self):
        item = cache.get(f"menu_{self.pk}_max_depth")
        if item is not None:
            return item
        
        self.items: MenuItemQuerySet
        items: MenuItemQuerySet = self.items.all().with_tree_fields().extra(
            order_by=["__tree.tree_depth"]
        )

        if items.exists():
            m = max([item.tree_depth for item in items])
            cache.set(f"menu_{self.pk}_max_depth", m)
            return m

        return 0

