"""Shoper e-commerce adapter.

Core MES rules stay in services and models. This module talks to one shop
provider and maps its identifiers onto Order.source / Variant.shoper_* fields.
Other storefronts should get their own adapter modules later.

Order status is synced both ways. Names below are the shop's default statuses.
A status that has no counterpart is left unchanged. A status just applied from
one side is not written back to that side.
"""

import json
import logging
import re
from datetime import datetime, timedelta
from urllib.parse import quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Customer, Label, Order, Variant
from .serializers import CustomerSerializer
from . import services as s

logger = logging.getLogger(__name__)

# Default shop status names (Ustawienia → Statusy zamówień). Ids differ per
# shop, so they are resolved from the statuses resource. POPMES "issued"
# (Wydane) has no shop status. These shop statuses have no POPMES status:
# oczekiwanie na dostawę, oczekiwanie na płatność, odrzucone, zwrócone,
# reklamowane. "przyjęte do realizacji" is the same fulfillment stage as
# "w trakcie kompletowania" on the way in; POPMES writes only the latter.
OUTBOUND = {
    "draft": "złożone",
    "producing": "w trakcie kompletowania",
    "awaiting_shipment": "gotowe do wysłania",
    "completed": "przesyłka wysłana",
    "cancelled": "anulowane",
}
INBOUND = {
    "złożone": "draft",
    "przyjęte do realizacji": "producing",
    "w trakcie kompletowania": "producing",
    "gotowe do wysłania": "awaiting_shipment",
    "przesyłka wysłana": "completed",
    "anulowane": "cancelled",
}
UNMAPPED_SHOP_STATUSES = (
    "oczekiwanie na dostawę",
    "oczekiwanie na płatność",
    "odrzucone",
    "zwrócone",
    "reklamowane",
)
DEFAULT_SHOP_STATUSES = tuple(INBOUND) + UNMAPPED_SHOP_STATUSES
SHOP_RANK = {
    "złożone": 0,
    "przyjęte do realizacji": 1,
    "w trakcie kompletowania": 1,
    "gotowe do wysłania": 2,
    "przesyłka wysłana": 3,
    "anulowane": 9,
}
LOCAL_RANK = {
    "draft": 0,
    "producing": 1,
    "awaiting_shipment": 2,
    "completed": 3,
    "issued": 4,
    "cancelled": 9,
}


def fetch_shop_order(number):
    base, token = _shop()
    order = _get(base, token, f"/webapi/rest/orders/{number}")
    if order.get("error"):
        raise ValidationError("Nie udało się odczytać zamówienia ze sklepu.")
    lines = []
    page = 1
    pages = 1
    filters = quote(json.dumps({"order_id": {"=": str(number)}}))
    while page <= pages:
        payload = _get(
            base,
            token,
            f"/webapi/rest/order-products?limit=50&page={page}&filters={filters}",
        )
        if payload.get("error"):
            raise ValidationError("Nie udało się odczytać pozycji zamówienia ze sklepu.")
        lines.extend(payload.get("list") or [])
        pages = int(payload.get("pages") or 1)
        page += 1
    return _normalize(order, lines)


def list_shop_order_ids(newer_than):
    """Newest shop order ids above the watermark. Stops when an older id appears."""
    base, token = _shop()
    found = []
    page = 1
    pages = 1
    while page <= pages and page <= 20:
        payload = _get(
            base,
            token,
            "/webapi/rest/orders?limit=50&page="
            + str(page)
            + "&order="
            + quote("order_id desc"),
        )
        if payload.get("error"):
            raise ValidationError("Nie udało się odczytać listy zamówień ze sklepu.")
        rows = payload.get("list") or []
        if not rows:
            break
        reached_older = False
        for row in rows:
            raw = str(row.get("order_id") or "").strip()
            if not raw.isdigit():
                continue
            number = int(raw)
            if number <= newer_than:
                reached_older = True
                continue
            if number not in found:
                found.append(number)
        if reached_older:
            break
        pages = int(payload.get("pages") or 1)
        page += 1
    return found


def import_newer_orders(user):
    """Import shop orders newer than the newest one already stored.

    An empty POPMES does not pull history. The first order stays a manual import,
    and that number becomes the watermark. Statuses of orders already stored are
    reconciled on the same pass.
    """
    stored = Order.objects.filter(source="shoper").values_list("external_id", flat=True)
    numbers = [int(value) for value in stored if str(value).isdigit()]
    if not numbers:
        return {
            "imported": [],
            "errors": [],
            "watermark": None,
            "statuses": _empty_statuses(),
        }
    floor = max(numbers)
    imported = []
    errors = []
    for number in list_shop_order_ids(floor):
        try:
            imported.append(import_shop_order(user, str(number)))
        except ValidationError as exc:
            errors.append({"number": str(number), "detail": _error_text(exc)})
    return {
        "imported": imported,
        "errors": errors,
        "watermark": floor,
        "statuses": sync_order_statuses(user),
    }


def import_shop_order(user, number):
    remote = fetch_shop_order(number)
    with transaction.atomic():
        order = _find(number)
        pairs = _variants(remote["lines"])
        before = _quantities(order) if order else {}
        after = {variant.pk: qty for variant, qty in pairs}
        differences = _differences(before, after, {variant.pk: variant for variant, _qty in pairs})
        if order and (order.confirmed_at or order.cancelled_at or order.issued_at):
            _remember(order, number)
            _take_status(user, order, remote)
            return _result(order, created=False, applied=False, differences=differences)
        if order and Label.objects.filter(item__order=order).exists() and differences:
            _remember(order, number)
            _take_status(user, order, remote)
            return _result(order, created=False, applied=False, differences=differences)
        created = order is None
        if created or differences:
            order = _apply(user, order, number, remote, pairs)
            _take_status(user, order, remote)
            return _result(
                order,
                created=created,
                applied=True,
                differences=differences,
                freshly_confirmed=order.confirmed_at is not None,
            )
        _remember(order, number)
        was_confirmed = order.confirmed_at is not None
        order = _confirm_imported(order, user, remote)
        _take_status(user, order, remote)
        return _result(
            order,
            created=False,
            applied=False,
            differences=[],
            freshly_confirmed=not was_confirmed and order.confirmed_at is not None,
        )


def _configured():
    return bool((settings.SHOPER_BASE_URL or "").strip() and (settings.SHOPER_TOKEN or "").strip())


def _shop():
    base = (settings.SHOPER_BASE_URL or "").rstrip("/")
    token = settings.SHOPER_TOKEN or ""
    if not base or not token:
        raise ValidationError("Brak konfiguracji odczytu Shopera.")
    return base, token


def _get(base, token, path):
    request = Request(
        base + path,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
    )
    try:
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode())
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise ValidationError("Nie udało się odczytać zamówienia ze sklepu.") from exc


def _put(base, token, path, payload):
    request = Request(
        base + path,
        data=json.dumps(payload).encode(),
        method="PUT",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(request, timeout=30) as response:
            raw = response.read().decode()
            return json.loads(raw) if raw else {}
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise ValidationError("Nie udało się zapisać statusu w sklepie.") from exc


def _normalize(order, lines):
    delivery = order.get("delivery_address") or order.get("billing_address") or {}
    billing = order.get("billing_address") or {}
    street, house = _street(delivery.get("street1"))
    person = " ".join(
        part.strip()
        for part in (delivery.get("firstname"), delivery.get("lastname"))
        if part and str(part).strip()
    )
    company = (delivery.get("company") or billing.get("company") or "").strip()
    return {
        "external_id": str(order.get("order_id") or ""),
        "status_id": str(order.get("status_id") or "").strip(),
        "email": (order.get("email") or "").strip(),
        "name": (company or person or "Klient ze sklepu")[:180],
        "phone": str(delivery.get("phone") or billing.get("phone") or "")[:50],
        "tax_id": str(billing.get("tax_identification_number") or "")[:30],
        "due": _due(order.get("delivery_date") or order.get("date")),
        "address": {
            "postal_code": str(delivery.get("postcode") or "").strip(),
            "city": str(delivery.get("city") or "").strip(),
            "street": street[:120],
            "house_number": house[:20],
            "apartment": str(delivery.get("street2") or "").strip()[:20],
        },
        "lines": [
            {
                "product_id": str(line.get("product_id") or ""),
                "stock_id": str(line.get("stock_id") or ""),
                "code": str(line.get("code") or ""),
                "name": str(line.get("name") or "Pozycja"),
                "quantity": line.get("quantity"),
            }
            for line in lines
        ],
    }


def _due(value):
    text = str(value or "").strip()
    if not text or text.startswith("0000"):
        return None
    parsed = None
    for size, fmt in ((19, "%Y-%m-%d %H:%M:%S"), (10, "%Y-%m-%d")):
        try:
            parsed = datetime.strptime(text[:size], fmt)
            break
        except ValueError:
            continue
    if parsed is None:
        return None
    if timezone.is_naive(parsed):
        return timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def _error_text(exc):
    detail = getattr(exc, "detail", exc)
    if isinstance(detail, (list, tuple)):
        return "; ".join(str(item) for item in detail)
    return str(detail)


def _street(value):
    text = str(value or "").strip()
    parts = text.rsplit(" ", 1)
    if len(parts) == 2 and parts[1][:1].isdigit():
        return parts[0], parts[1]
    return text or "Adres", "-"


def _marked(notes, number):
    return (
        re.search(rf"(?<![0-9])SHOPER:{re.escape(str(number))}(?![0-9])", notes or "")
        is not None
    )


def _find(number):
    order = Order.objects.select_for_update().filter(source="shoper", external_id=number).first()
    if order:
        return order
    marked = (
        Order.objects.select_for_update()
        .filter(internal_notes__contains=f"SHOPER:{number}")
        .order_by("id")
    )
    return next((item for item in marked if _marked(item.internal_notes, number)), None)


def _variants(lines):
    if not lines:
        raise ValidationError("Zamówienie w sklepie nie ma pozycji.")
    totals = {}
    variants = {}
    for line in lines:
        variant = _variant(line)
        qty = s.integer(line["quantity"])
        totals[variant.pk] = totals.get(variant.pk, 0) + qty
        variants[variant.pk] = variant
    return [(variants[key], totals[key]) for key in totals]


def _variant(line):
    stock = line["stock_id"]
    product = line["product_id"]
    code = line["code"]
    found = None
    if stock:
        found = Variant.objects.filter(
            shoper_stock_id=stock, active=True, product__active=True
        ).first()
    if found is None and product:
        found = Variant.objects.filter(
            shoper_product_id=product, active=True, product__active=True
        ).first()
    if found is None:
        for key in (code, product):
            if not key:
                continue
            found = Variant.objects.filter(sku=key, active=True, product__active=True).first()
            if found:
                break
    if found is None:
        raise ValidationError(
            f"Brak wariantu POPMES dla pozycji {line['name']} "
            f"(produkt {product or '-'}, stan {stock or '-'})."
        )
    return found


def _quantities(order):
    return {item.variant_id: item.quantity for item in order.items.all()}


def _differences(before, after, variants):
    rows = []
    for variant_id in sorted(set(before) | set(after)):
        old = before.get(variant_id, 0)
        new = after.get(variant_id, 0)
        if old == new:
            continue
        variant = variants.get(variant_id) or Variant.objects.filter(pk=variant_id).first()
        kind = "quantity"
        if old == 0:
            kind = "added"
        elif new == 0:
            kind = "removed"
        rows.append(
            {
                "kind": kind,
                "variant_id": variant_id,
                "sku": variant.sku if variant else "",
                "name": variant.name if variant else "",
                "before": old,
                "after": new,
            }
        )
    return rows


def _remember(order, number):
    order.source = "shoper"
    order.external_id = number
    if not _marked(order.internal_notes, number):
        note = (order.internal_notes or "").strip()
        order.internal_notes = (note + "\n" if note else "") + f"SHOPER:{number}"
    order.save(update_fields=["source", "external_id", "internal_notes"])


def _apply(user, order, number, remote, pairs):
    customer = _customer(remote, number, order)
    address_id = f"shoper-{number}"
    address = next(item for item in customer.delivery_addresses if item["id"] == address_id)
    created = order is None
    if created:
        order = Order.objects.create(
            created_by=user,
            workspace=s.current_workspace(user),
            source="shoper",
            external_id=number,
            external_status=str(remote.get("status_id") or "").strip(),
        )
    else:
        order.items.all().delete()
        order.source = "shoper"
        order.external_id = number
    order.customer = customer
    order.delivery = "courier"
    order.delivery_address_id = address_id
    order.address = address["name"] + "\n" + address["address"]
    order.priority = "normal"
    order.due_at = order.due_at or remote.get("due") or (timezone.now() + timedelta(days=2))
    notes = (order.internal_notes or "").replace(
        "Szkic ze sklepu. Niezatwierdzony.", "Ze sklepu."
    )
    if not _marked(notes, number):
        notes = f"SHOPER:{number}\nZe sklepu."
    order.internal_notes = notes
    if created:
        order.production_notes = f"Shoper {number}"
    try:
        order.save()
    except IntegrityError as exc:
        raise ValidationError("To zamówienie sklepu jest już zapisane.") from exc
    for variant, qty in pairs:
        item = order.items.model(order=order, variant=variant, quantity=qty)
        s.snapshot_item(item, variant)
        item.save()
    s.event(
        order,
        user,
        "Zaimportowano zamówienie ze sklepu"
        if created
        else "Zaktualizowano zamówienie ze sklepu",
        source="shoper",
        external_id=number,
    )
    return _confirm_imported(order, user, remote)


def _has_logo(order):
    return any(item.custom_label for item in order.items.all())


def _confirm_imported(order, user, remote):
    if not order.due_at:
        order.due_at = remote.get("due") or (timezone.now() + timedelta(days=2))
    order.internal_notes = (order.internal_notes or "").replace(
        "Szkic ze sklepu. Niezatwierdzony.", "Ze sklepu."
    )
    if _has_logo(order):
        if "Czeka na akceptację logo." not in (order.internal_notes or ""):
            note = (order.internal_notes or "").strip()
            order.internal_notes = (
                note + "\n" if note else ""
            ) + "Czeka na akceptację logo."
            s.event(
                order,
                user,
                "Zapytanie z logo czeka na akceptację",
                source="shoper",
                external_id=order.external_id,
            )
        order.save()
        return order
    order.save()
    if not order.confirmed_at:
        s.confirm(order, user)
    return order


def _customer(remote, number, current):
    address_id = f"shoper-{number}"
    address = {"id": address_id, "name": "Dostawa", **remote["address"]}
    email = remote["email"]
    customer = Customer.objects.filter(email__iexact=email).first() if email else None
    if customer is None and current is not None and current.customer_id and not email:
        customer = current.customer
    if customer is None:
        form = CustomerSerializer(
            data={
                "name": remote["name"],
                "contact": "",
                "email": email,
                "phone": remote["phone"],
                "tax_id": remote["tax_id"],
                "address": "",
                "active": True,
                "delivery_addresses": [address],
            }
        )
    else:
        addresses = [
            item for item in (customer.delivery_addresses or []) if item.get("id") != address_id
        ]
        addresses.append(address)
        form = CustomerSerializer(
            customer,
            data={
                "name": customer.name or remote["name"],
                "active": True,
                "delivery_addresses": addresses,
            },
            partial=True,
        )
    form.is_valid(raise_exception=True)
    return form.save()


def _result(order, created, applied, differences, freshly_confirmed=False):
    items = list(order.items.all())
    return {
        "id": order.pk,
        "number": order.number,
        "created": created,
        "applied": applied,
        "confirmed": order.confirmed_at is not None,
        "freshly_confirmed": freshly_confirmed,
        "allocated": sum(item.allocated for item in items),
        "to_produce": sum(s.to_produce(item) for item in items),
        "awaiting_acceptance": any(item.custom_label for item in items)
        and order.confirmed_at is None,
        "differences": differences,
    }


def _norm(value):
    return " ".join(str(value or "").strip().casefold().split())


def _status_names(row):
    names = []
    translations = row.get("translations") or {}
    if isinstance(translations, dict):
        values = list(translations.values())
    elif isinstance(translations, list):
        values = translations
    else:
        values = []
    for value in values:
        if isinstance(value, dict) and value.get("name"):
            names.append(value["name"])
        elif isinstance(value, str) and value.strip():
            names.append(value)
    if row.get("name"):
        names.append(row["name"])
    return names


class StatusCatalog:
    """Shop status ids resolved by the default Polish names."""

    def __init__(self, rows):
        self.by_id = {}
        self.by_name = {}
        for row in rows or []:
            status_id = str(row.get("status_id") or "").strip()
            if not status_id:
                continue
            names = [_norm(name) for name in _status_names(row)]
            names = [name for name in names if name]
            active = str(row.get("active", "1")).strip() not in ("0", "false", "False")
            self.by_id[status_id] = names
            for name in names:
                self.by_name.setdefault(name, []).append((status_id, active))

    def names_for(self, status_id):
        return self.by_id.get(str(status_id or "").strip(), [])

    def id_for(self, name):
        hits = self.by_name.get(_norm(name), [])
        active = [status_id for status_id, is_active in hits if is_active]
        chosen = active or [status_id for status_id, _is_active in hits]
        return chosen[0] if chosen else None

    def popmes_for(self, status_id):
        found = None
        for name in self.names_for(status_id):
            mapped = INBOUND.get(name)
            if mapped is None:
                continue
            if found is not None and found != mapped:
                return None
            found = mapped
        return found

    def rank_for(self, status_id):
        ranks = {SHOP_RANK[name] for name in self.names_for(status_id) if name in SHOP_RANK}
        if len(ranks) == 1:
            return next(iter(ranks))
        return None


def _rows(payload):
    if isinstance(payload, list):
        return payload
    return (payload or {}).get("list") or []


def fetch_status_catalog():
    base, token = _shop()
    rows = []
    page = 1
    pages = 1
    while page <= pages and page <= 20:
        payload = _get(base, token, f"/webapi/rest/statuses?limit=50&page={page}")
        if isinstance(payload, dict) and payload.get("error"):
            raise ValidationError("Nie udało się odczytać statusów sklepu.")
        rows.extend(_rows(payload))
        pages = int((payload or {}).get("pages") or 1) if isinstance(payload, dict) else 1
        page += 1
    return StatusCatalog(rows)


def fetch_shop_statuses(numbers):
    """Shop status id for each known order id. Missing rows are read one by one."""
    base, token = _shop()
    pending = []
    for number in numbers:
        text = str(number).strip()
        if text.isdigit() and text not in pending:
            pending.append(text)
    found = {}
    for start in range(0, len(pending), 40):
        chunk = pending[start : start + 40]
        filters = quote(json.dumps({"order_id": {"IN": chunk}}))
        page = 1
        pages = 1
        while page <= pages and page <= 10:
            payload = _get(
                base,
                token,
                f"/webapi/rest/orders?limit=50&page={page}&filters={filters}",
            )
            if isinstance(payload, dict) and payload.get("error"):
                raise ValidationError("Nie udało się odczytać statusów zamówień ze sklepu.")
            for row in _rows(payload):
                order_id = str(row.get("order_id") or "").strip()
                status_id = str(row.get("status_id") or "").strip()
                if order_id and status_id:
                    found[order_id] = status_id
            pages = int((payload or {}).get("pages") or 1) if isinstance(payload, dict) else 1
            page += 1
    for number in pending:
        if number in found:
            continue
        try:
            payload = _get(base, token, f"/webapi/rest/orders/{number}")
        except ValidationError:
            continue
        if isinstance(payload, dict) and payload.get("error"):
            continue
        status_id = str((payload or {}).get("status_id") or "").strip()
        if status_id:
            found[number] = status_id
    return found


def _empty_statuses():
    return {"checked": 0, "updated": [], "unmapped": [], "errors": []}


def _local_status(order):
    cache = getattr(order, "_prefetched_objects_cache", None)
    if cache:
        cache.pop("items", None)
    return s.status(order)


def _shop_change_pending(order, catalog, status_id):
    """True when an already stored shop status still needs a local move."""
    mapped = catalog.popmes_for(status_id)
    local = _local_status(order)
    if mapped == "cancelled":
        return local != "cancelled"
    if not mapped or local == "cancelled":
        return False
    if LOCAL_RANK[local] >= LOCAL_RANK[mapped]:
        return False
    if mapped == "completed":
        return True
    return local == "draft"


def _advance_local(order, user, mapped):
    """Move POPMES forward toward the shop status. Never invents progress."""
    before = _local_status(order)
    if mapped in ("producing", "awaiting_shipment", "completed") and before == "draft":
        try:
            s.confirm(order, user)
        except ValidationError:
            return _local_status(order) != before
    if mapped == "completed" and _local_status(order) not in (
        "completed",
        "issued",
        "cancelled",
    ):
        try:
            s.ship_order(order, user)
        except ValidationError:
            return _local_status(order) != before
    return _local_status(order) != before


def apply_remote_status(user, order, status_id, catalog=None):
    """Apply one shop status to the matching POPMES order.

    The shop status is remembered first in spirit: after this returns, a push
    sees the local status as already aligned and does not write it back.
    A shop status that is behind POPMES does not rewind production, shipment,
    or issue. A cancelled POPMES order stays cancelled.
    """
    status_id = str(status_id or "").strip()
    if not status_id:
        return "missing"
    if catalog is None:
        catalog = fetch_status_catalog()
    with transaction.atomic():
        current = Order.objects.select_for_update().get(pk=order.pk)
        if current.external_status == status_id and not _shop_change_pending(
            current, catalog, status_id
        ):
            if current.synced_status != _local_status(current):
                return "push"
            return "same"
        mapped = catalog.popmes_for(status_id)
        before = _local_status(current)
        if before != "cancelled" and mapped == "cancelled":
            s.cancel_order(current, user, "Status w sklepie: anulowane")
        elif (
            before != "cancelled"
            and mapped in LOCAL_RANK
            and LOCAL_RANK[before] < LOCAL_RANK[mapped]
        ):
            _advance_local(current, user, mapped)
        after = _local_status(current)
        previous = current.external_status
        current.external_status = status_id
        current.synced_status = after
        current.save(update_fields=["external_status", "synced_status"])
        order.external_status = status_id
        order.synced_status = after
        order.cancelled_at = current.cancelled_at
        order.confirmed_at = current.confirmed_at
        order.issued_at = current.issued_at
        if after != before:
            return "updated"
        if mapped is None and previous != status_id:
            return "unmapped"
        return "kept"


def _schedule_push(order):
    order_id = order.pk
    transaction.on_commit(lambda order_id=order_id: push_order_status(order_id))


def _take_status(user, order, remote):
    status_id = str((remote or {}).get("status_id") or "").strip()
    if not status_id or not _configured():
        return
    try:
        outcome = apply_remote_status(user, order, status_id)
    except ValidationError:
        return
    if outcome == "push":
        _schedule_push(order)


def sync_order_statuses(user):
    """Pull shop statuses for stored orders and apply the ones that moved."""
    if not _configured():
        return _empty_statuses()
    rows = list(
        Order.objects.filter(source="shoper", cancelled_at__isnull=True)
        .exclude(external_id="")
        .order_by("id")
    )
    numbers = [row.external_id for row in rows if str(row.external_id).isdigit()]
    if not numbers:
        return _empty_statuses()
    try:
        remote = fetch_shop_statuses(numbers)
        catalog = fetch_status_catalog()
    except ValidationError as exc:
        return {
            "checked": len(numbers),
            "updated": [],
            "unmapped": [],
            "errors": [{"number": "", "detail": _error_text(exc)}],
        }
    updated = []
    unmapped = []
    errors = []
    for row in rows:
        status_id = remote.get(str(row.external_id))
        if not status_id:
            continue
        try:
            outcome = apply_remote_status(user, row, status_id, catalog)
        except ValidationError as exc:
            errors.append({"number": str(row.external_id), "detail": _error_text(exc)})
            continue
        if outcome == "push":
            _schedule_push(row)
        elif outcome == "updated":
            updated.append(str(row.external_id))
        elif outcome == "unmapped":
            unmapped.append({"number": str(row.external_id), "status_id": str(status_id)})
    return {
        "checked": len(numbers),
        "updated": updated,
        "unmapped": unmapped,
        "errors": errors,
    }


def _align(order, local):
    if order.synced_status == local:
        return
    Order.objects.filter(pk=order.pk).update(synced_status=local)


def push_order_status(order_id):
    """Write a local status change to the shop.

    Does nothing when the shop is already there, when POPMES has no shop
    status for this stage, or when the shop status has no POPMES counterpart.
    A shop status is not moved backwards. Failures stay out of the message
    text so a token or shop address is not reported.
    """
    if not _configured():
        return "skipped"
    try:
        return _push_order_status(order_id)
    except ValidationError:
        logger.warning("Shop status was not updated for order %s.", order_id)
        return "error"


def _push_order_status(order_id):
    order = (
        Order.objects.filter(pk=order_id, source="shoper").exclude(external_id="").first()
    )
    if order is None:
        return "skipped"
    local = _local_status(order)
    if local == order.synced_status:
        return "same"
    target_name = OUTBOUND.get(local)
    if target_name is None:
        _align(order, local)
        return "left"
    catalog = fetch_status_catalog()
    target_id = catalog.id_for(target_name)
    if not target_id or not str(target_id).isdigit():
        _align(order, local)
        return "left"
    if order.external_status == str(target_id):
        _align(order, local)
        return "same"
    remote_rank = catalog.rank_for(order.external_status) if order.external_status else None
    if order.external_status and remote_rank is None:
        _align(order, local)
        return "left"
    target_rank = SHOP_RANK[_norm(target_name)]
    if remote_rank is not None and target_rank < remote_rank and local != "cancelled":
        _align(order, local)
        return "left"
    base, token = _shop()
    _put(
        base,
        token,
        f"/webapi/rest/orders/{order.external_id}",
        {"status_id": int(target_id)},
    )
    Order.objects.filter(pk=order.pk).update(
        external_status=str(target_id), synced_status=local
    )
    return "pushed"
