import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


def mass(**kwargs):
    return models.DecimalField(max_digits=14, decimal_places=3, **kwargs)


class Product(models.Model):
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=160)
    instruction = models.TextField(blank=True)
    color = models.CharField(max_length=7, default="#cf8c38")
    active = models.BooleanField(default=True)


class Variant(models.Model):
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    sku = models.CharField(max_length=60, unique=True)
    name = models.CharField(max_length=160)
    # Legacy packed quantity for the variant. Kept for API and DB compatibility
    # while unit_of_measure describes what the number means (g, pcs, ml, …).
    weight_g = mass()
    unit_of_measure = models.CharField(max_length=16, default="g")
    packaging = models.CharField(max_length=160, blank=True, default="")
    custom_label = models.BooleanField(default=False)
    instruction = models.TextField(blank=True)
    active = models.BooleanField(default=True)
    shoper_product_id = models.CharField(max_length=40, null=True, blank=True, unique=True)
    shoper_stock_id = models.CharField(max_length=40, null=True, blank=True, unique=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(weight_g__gt=0), name="variant_positive_weight"
            )
        ]


class Customer(models.Model):
    delivery_addresses = models.JSONField(default=list, blank=True)
    name = models.CharField(max_length=180)
    contact = models.CharField(max_length=180, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=50, blank=True)
    tax_id = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    active = models.BooleanField(default=True)


class Order(models.Model):
    created_at = models.DateTimeField(default=timezone.now)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    customer = models.ForeignKey(
        Customer, null=True, blank=True, on_delete=models.PROTECT
    )
    customer_snapshot = models.JSONField(default=dict)
    delivery_address_id = models.CharField(max_length=64, blank=True)
    due_at = models.DateTimeField(null=True, blank=True)
    priority = models.CharField(max_length=10, default="normal")
    delivery = models.CharField(max_length=15, default="courier")
    address = models.TextField(blank=True)
    production_notes = models.TextField(blank=True)
    packing_notes = models.TextField(blank=True)
    internal_notes = models.TextField(blank=True)
    confirmed_at = models.DateTimeField(null=True)
    completed_at = models.DateTimeField(null=True)
    issued_at = models.DateTimeField(null=True)
    cancelled_at = models.DateTimeField(null=True)
    hold_reason = models.TextField(blank=True)
    version = models.PositiveIntegerField(default=1)
    source = models.CharField(max_length=20, blank=True, default="")
    external_id = models.CharField(max_length=40, blank=True, default="")
    # Last shop status id we have seen, and the POPMES status aligned with it.
    # A status learned from the shop is not written back while these still match.
    external_status = models.CharField(max_length=40, blank=True, default="")
    synced_status = models.CharField(max_length=40, blank=True, default="")
    workspace = models.ForeignKey(
        "Workspace",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="orders",
    )

    class Meta:
        indexes = [
            models.Index(fields=["due_at"], name="order_due_at"),
            models.Index(fields=["confirmed_at"], name="order_confirmed_at"),
            models.Index(fields=["cancelled_at", "issued_at"], name="order_open_flags"),
            models.Index(fields=["workspace", "due_at", "id"], name="order_workspace_due"),
            models.Index(fields=["source", "external_id"], name="order_external_lookup"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["source", "external_id"],
                condition=~Q(external_id=""),
                name="order_one_external_id",
            )
        ]

    @property
    def number(self):
        logo = any(item.custom_label for item in self.items.all())
        if self.source == "shoper" and str(self.external_id).isdigit():
            return f"{self.external_id}-L" if logo else f"{self.external_id}-S"
        base = f"ZAM-{timezone.localtime(self.created_at).year}-{self.pk:05d}"
        return f"{base}-L" if logo else base


class SetLine(models.Model):
    """One finished component inside a product set. Quantity is packs per one set."""

    variant = models.ForeignKey(
        Variant, related_name="set_lines", on_delete=models.CASCADE
    )
    component = models.ForeignKey(
        Variant, related_name="used_in_sets", on_delete=models.PROTECT
    )
    quantity = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["variant", "component"], name="one_component_per_set"
            ),
            models.CheckConstraint(
                condition=Q(quantity__gt=0), name="set_line_positive"
            ),
        ]


class Item(models.Model):
    order = models.ForeignKey(Order, related_name="items", on_delete=models.CASCADE)
    assembly = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        related_name="components",
        on_delete=models.CASCADE,
    )
    variant = models.ForeignKey(Variant, on_delete=models.PROTECT)
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    name = models.CharField(max_length=160)
    product_name = models.CharField(max_length=160)
    weight_g = mass()
    packaging = models.CharField(max_length=160)
    custom_label = models.BooleanField(default=False)
    instruction = models.TextField(blank=True)
    quantity = models.PositiveIntegerField()
    produced = models.PositiveIntegerField(default=0)
    allocated = models.PositiveIntegerField(default=0)
    packed = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gt=0), name="item_positive_qty"
            ),
            models.CheckConstraint(
                condition=Q(produced__lte=models.F("quantity")),
                name="item_produced_lte_qty",
            ),
            models.CheckConstraint(
                condition=Q(allocated__lte=models.F("quantity")),
                name="item_allocated_lte_qty",
            ),
            models.CheckConstraint(
                condition=Q(produced__lte=models.F("quantity") - models.F("allocated")),
                name="item_covered_lte_qty",
            ),
            models.CheckConstraint(
                condition=Q(packed__lte=models.F("allocated") + models.F("produced")),
                name="item_shipped_lte_ready",
            ),
            models.CheckConstraint(
                condition=Q(packed__lte=models.F("quantity")),
                name="item_packed_lte_qty",
            ),
        ]


class Task(models.Model):
    order = models.ForeignKey(Order, related_name="tasks", on_delete=models.CASCADE)
    kind = models.CharField(max_length=12)  # production / shipping
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    product_name = models.CharField(max_length=160)
    instruction = models.TextField(blank=True)
    item = models.ForeignKey(
        Item, null=True, blank=True, related_name="tasks", on_delete=models.CASCADE
    )
    target_g = mass(default=0)
    produced_g = mass(default=0)
    started_at = models.DateTimeField(null=True)
    hold_reason = models.TextField(blank=True)
    supplemental = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["kind", "item"],
                condition=Q(item__isnull=False),
                name="one_task_per_item_kind",
            )
        ]


class Batch(models.Model):
    origin = models.ForeignKey(Task, related_name="batches", on_delete=models.PROTECT)
    order = models.ForeignKey(
        Order, null=True, blank=True, related_name="batches", on_delete=models.PROTECT
    )
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    created_at = models.DateTimeField(default=timezone.now)
    available_g = mass(default=0)

    @property
    def number(self):
        return f"PART-{timezone.localtime(self.created_at):%Y%m%d}-{self.pk:05d}"

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(available_g__gte=0), name="batch_nonnegative"
            )
        ]


def label_path(instance, filename):
    return f"labels/{instance.item.order_id}/{uuid.uuid4().hex}"


class Label(models.Model):
    item = models.ForeignKey(Item, related_name="labels", on_delete=models.PROTECT)
    version = models.PositiveIntegerField()
    file = models.FileField(upload_to=label_path)
    filename = models.CharField(max_length=200)
    mime = models.CharField(max_length=50)
    uploaded_at = models.DateTimeField(default=timezone.now)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    approved_at = models.DateTimeField(null=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+"
    )
    # File hash identifies the design. A later upload is a new version and
    # does not retag packs already produced against an earlier file.
    content_sha256 = models.CharField(max_length=64, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["item", "version"], name="unique_label_version"
            )
        ]


class Report(models.Model):
    task = models.ForeignKey(Task, related_name="reports", on_delete=models.PROTECT)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(default=timezone.now)
    grams = mass(default=0)  # good production OR total packing consumption
    waste_g = mass(default=0)
    units = models.PositiveIntegerField(default=0)
    measured = models.BooleanField(default=False)
    batch = models.ForeignKey(Batch, null=True, on_delete=models.PROTECT)
    label = models.ForeignKey(Label, null=True, on_delete=models.PROTECT)
    note = models.TextField(blank=True)


class Movement(models.Model):
    batch = models.ForeignKey(Batch, related_name="movements", on_delete=models.PROTECT)
    order = models.ForeignKey(Order, null=True, blank=True, on_delete=models.PROTECT)
    report = models.ForeignKey(
        Report, null=True, related_name="movements", on_delete=models.PROTECT
    )
    delta_g = mass()
    reason = models.TextField()
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(default=timezone.now)


class Shipment(models.Model):
    order = models.ForeignKey(Order, related_name="shipments", on_delete=models.PROTECT)
    created_at = models.DateTimeField(default=timezone.now)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    address = models.TextField(blank=True)
    note = models.TextField(blank=True)

    @property
    def number(self):
        return f"PRZ-{timezone.localtime(self.created_at).year}-{self.pk:05d}"


class ShipmentLine(models.Model):
    shipment = models.ForeignKey(
        Shipment, related_name="lines", on_delete=models.CASCADE
    )
    item = models.ForeignKey(Item, related_name="shipment_lines", on_delete=models.PROTECT)
    units = models.PositiveIntegerField()
    report = models.OneToOneField(
        Report, null=True, related_name="shipment_line", on_delete=models.PROTECT
    )


class Correction(models.Model):
    report = models.OneToOneField(
        Report, related_name="correction", on_delete=models.PROTECT
    )
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(default=timezone.now)
    reason = models.TextField()
    restored_mass = models.BooleanField(default=False)


class WorkSession(models.Model):
    task = models.ForeignKey(Task, related_name="sessions", on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["task", "user"],
                condition=Q(ended_at__isnull=True),
                name="one_running_session",
            )
        ]


class Event(models.Model):
    order = models.ForeignKey(
        Order, null=True, related_name="events", on_delete=models.CASCADE
    )
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(default=timezone.now)
    action = models.CharField(max_length=100)
    detail = models.JSONField(default=dict)

    class Meta:
        indexes = [
            models.Index(fields=["order", "-id"], name="event_order_recent"),
        ]


class StockCategory(models.Model):
    name = models.CharField(max_length=80, unique=True)
    position = models.PositiveIntegerField(default=0)
    system = models.BooleanField(default=False)


class Supplier(models.Model):
    name = models.CharField(max_length=180, unique=True)
    contact = models.CharField(max_length=180, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=50, blank=True)
    active = models.BooleanField(default=True)


class StockItem(models.Model):
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=180)
    group = models.CharField(max_length=20)
    unit = models.CharField(max_length=10)
    quantity = mass(default=0)
    reserved = mass(default=0)
    position = models.PositiveIntegerField(default=0)
    category = models.ForeignKey(
        StockCategory, null=True, blank=True, related_name="items", on_delete=models.PROTECT
    )
    variant = models.ForeignKey(
        "Variant", null=True, blank=True, on_delete=models.PROTECT
    )
    supplier = models.ForeignKey(
        Supplier, null=True, blank=True, related_name="materials", on_delete=models.PROTECT
    )
    # Finished logo packs are a separate lot: same catalog variant, but only
    # the matching design hash and label version may be reserved. Empty hash
    # and artwork_unknown=False is the shared pool for standard products.
    # artwork_unknown marks legacy logo stock whose graphic cannot be proven.
    artwork_sha256 = models.CharField(max_length=64, blank=True, default="")
    artwork_version = models.PositiveIntegerField(null=True, blank=True)
    artwork_unknown = models.BooleanField(default=False)
    archived = models.BooleanField(default=False)
    label = models.ForeignKey(
        Label, null=True, blank=True, related_name="stock_lots", on_delete=models.PROTECT
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["variant"],
                condition=Q(variant__isnull=False, artwork_unknown=False, artwork_sha256=""),
                name="one_plain_stock_per_variant",
            ),
            models.UniqueConstraint(
                fields=["variant", "artwork_sha256", "artwork_version"],
                condition=~Q(artwork_sha256=""),
                name="one_stock_per_artwork_version",
            ),
            models.UniqueConstraint(
                fields=["variant"],
                condition=Q(artwork_unknown=True),
                name="one_unknown_artwork_stock",
            ),
            models.CheckConstraint(
                condition=Q(quantity__gte=0), name="stock_quantity_nonnegative"
            ),
            models.CheckConstraint(
                condition=Q(reserved__gte=0), name="stock_reserved_nonnegative"
            ),
            models.CheckConstraint(
                condition=Q(reserved__lte=models.F("quantity")),
                name="stock_reserved_lte_quantity",
            ),
            models.CheckConstraint(
                condition=Q(artwork_sha256="") | Q(artwork_version__isnull=False),
                name="artwork_stock_has_version",
            ),
            models.CheckConstraint(
                condition=Q(artwork_unknown=False) | Q(artwork_sha256=""),
                name="unknown_artwork_has_no_hash",
            ),
        ]
        indexes = [
            models.Index(
                fields=["variant", "artwork_sha256", "artwork_version"],
                name="stock_artwork_lookup",
            )
        ]


class ItemLot(models.Model):
    """Units of one order line held in one finished-goods lot."""

    item = models.ForeignKey(Item, related_name="lots", on_delete=models.CASCADE)
    stock = models.ForeignKey(
        StockItem, related_name="order_holds", on_delete=models.PROTECT
    )
    allocated = models.PositiveIntegerField(default=0)
    produced = models.PositiveIntegerField(default=0)
    packed = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["item", "stock"], name="one_lot_hold_per_stock"
            ),
            models.CheckConstraint(
                condition=Q(packed__lte=models.F("allocated") + models.F("produced")),
                name="lot_packed_lte_ready",
            ),
        ]


class Recipe(models.Model):
    variant = models.OneToOneField(
        Variant, related_name="recipe", on_delete=models.CASCADE
    )


class RecipeLine(models.Model):
    recipe = models.ForeignKey(Recipe, related_name="lines", on_delete=models.CASCADE)
    stock = models.ForeignKey(StockItem, related_name="recipe_lines", on_delete=models.PROTECT)
    quantity = mass()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["recipe", "stock"], name="one_ingredient_per_recipe"
            ),
            models.CheckConstraint(
                condition=Q(quantity__gt=0), name="recipe_line_positive"
            ),
        ]


class StockMove(models.Model):
    item = models.ForeignKey(StockItem, related_name="moves", on_delete=models.PROTECT)
    delta = mass()
    reserved_delta = mass(default=0)
    quantity_after = mass()
    reason = models.TextField()
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    report = models.ForeignKey(
        "Report", null=True, blank=True, on_delete=models.PROTECT
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["item", "-id"], name="stock_move_item_recent"),
        ]


class LoginAttempt(models.Model):
    """Shared login counter. The value is a hash of the client address, not a password."""

    ident = models.CharField(max_length=64)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["ident", "created_at"], name="login_attempt_window"),
        ]


class LoginBucket(models.Model):
    """One counter per address or account, locked while a login attempt is recorded."""

    ident = models.CharField(max_length=80, unique=True)
    window_start = models.DateTimeField()
    attempts = models.PositiveIntegerField(default=0)


class Organization(models.Model):
    name = models.CharField(max_length=80, default="Organizacja")
    default_language = models.CharField(max_length=5, default="pl")
    theme = models.CharField(max_length=20, default="plum")
    # Built-in profile: order → make → pack/ship. Other profiles stay future work.
    process_profile = models.CharField(max_length=40, default="order_make_pack_ship")


class Workspace(models.Model):
    name = models.CharField(max_length=80, unique=True)
    active = models.BooleanField(default=True)
    primary = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["primary"],
                condition=Q(primary=True),
                name="one_primary_workspace",
            )
        ]


class Assignment(models.Model):
    """A staff card on the work board, separate from a production order task."""

    workspace = models.ForeignKey(
        Workspace, on_delete=models.CASCADE, related_name="assignments"
    )
    title = models.CharField(max_length=160)
    detail = models.TextField(blank=True)
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assignments",
    )
    column = models.CharField(max_length=12, default="todo")
    position = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_assignments",
    )
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(column__in=["todo", "doing", "done"]),
                name="assignment_column",
            )
        ]
        indexes = [
            models.Index(
                fields=["workspace", "column", "position"],
                name="assignment_board_order",
            )
        ]


class Profile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    phone = models.CharField(max_length=40, blank=True)
    street = models.CharField(max_length=180, blank=True)
    postal_code = models.CharField(max_length=20, blank=True)
    city = models.CharField(max_length=80, blank=True)
    country = models.CharField(max_length=80, blank=True, default="Polska")
    language = models.CharField(max_length=5, default="pl")
    timezone = models.CharField(max_length=64, default="Europe/Warsaw")
    start_page = models.CharField(max_length=20, default="dashboard")
    appearance = models.CharField(max_length=10, default="light")
    orders_filter = models.CharField(max_length=32, default="all")
    current_workspace = models.ForeignKey(
        Workspace, null=True, blank=True, on_delete=models.SET_NULL, related_name="members"
    )


class UndoAction(models.Model):
    """The one change this user can take back, like a single Ctrl+Z."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="undo_action"
    )
    label = models.CharField(max_length=180)
    kind = models.CharField(max_length=40)
    payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(default=timezone.now)


class RequestReceipt(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    key = models.UUIDField()
    fingerprint = models.CharField(max_length=64)
    response = models.JSONField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "key"], name="unique_request_per_user"
            )
        ]
        indexes = [
            models.Index(fields=["created_at"], name="request_receipt_created"),
        ]
