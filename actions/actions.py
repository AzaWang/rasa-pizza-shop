"""Custom actions for Pizza Shop Assistant."""

import re
from typing import Any, Dict, List, Text, Tuple

from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.events import SlotSet

try:
    from database import db
except ModuleNotFoundError:
    from actions.database import db


PIZZA_ALIAS_MAP = {
    "margherita": "margherita",
    "margerina": "margherita",
    "marguerita": "margherita",
    "marinara": "marinara",
    "mariara": "marinara",
    "hawaiian": "hawaiian",
    "hawaina": "hawaiian",
}

DRINK_ALIAS_MAP = {
    "orange juice": "juice",
    "juice": "juice",
    "fanta orange": "fanta_orange",
    "fanta": "fanta_orange",
    "sprite": "sprite",
    "coke": "cola",
    "cola": "cola",
    "water": "water",
    "beer": "beer",
    "wine": "wine",
}

WEEKDAYS = [
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
]


def _normalize_pizza_type(value: Text) -> Text:
    return PIZZA_ALIAS_MAP.get((value or "").lower().strip(), (value or "").lower().strip())


def _normalize_drink_type(value: Text) -> Text:
    return DRINK_ALIAS_MAP.get((value or "").lower().strip(), (value or "").lower().strip())


def _parse_toppings(toppings_text: Text) -> List[Text]:
    if not toppings_text:
        return []
    parts = re.split(r",|\band\b", toppings_text, flags=re.IGNORECASE)
    return [p.strip().lower() for p in parts if p.strip()]


def _extract_pizzas_from_text(text: Text) -> List[Tuple[Text, Text, List[Text]]]:
    if not text:
        return []

    pattern = re.compile(
        r"\b(?:one|a|an|1)?\s*(?P<size>small|medium|large)\s+"
        r"(?P<pizza>margherita|margerina|marguerita|marinara|mariara|hawaiian|hawaina)\b"
        r"(?:\s+pizzas?)?"
        r"(?:\s+with\s+(?P<toppings>[a-zA-Z\s,]+?))?"
        r"(?=\s*(?:,|\.|;|\u3002|\uFF0C|\uFF1B|\band\s+(?:(?:one|a|an|1)\s+)?(?:small|medium|large)\b|$))",
        re.IGNORECASE,
    )

    pizzas: List[Tuple[Text, Text, List[Text]]] = []
    for match in pattern.finditer(text):
        size = (match.group("size") or "").lower().strip()
        pizza_type = _normalize_pizza_type(match.group("pizza") or "")
        toppings = _parse_toppings(match.group("toppings") or "")
        pizzas.append((size, pizza_type, toppings))
    return pizzas


def _extract_drinks_from_text(text: Text) -> List[Text]:
    if not text:
        return []

    aliases = sorted(DRINK_ALIAS_MAP.keys(), key=len, reverse=True)
    pattern = re.compile(r"\b(" + "|".join(re.escape(a) for a in aliases) + r")\b", re.IGNORECASE)
    return [_normalize_drink_type(m.group(1)) for m in pattern.finditer(text)]


def _format_added_line(item: Dict[str, Any]) -> Text:
    item_name = item.get("pizza_type") or item.get("name")
    if item.get("type") == "pizza":
        toppings = item.get("toppings") or []
        toppings_text = f" (toppings: {', '.join(toppings)})" if toppings else ""
        return f"- {item.get('size')} {item_name}{toppings_text}: €{item.get('price', 0.0):.2f}"
    return f"- {item_name}: €{item.get('price', 0.0):.2f}"


def _format_order_item_summary(item: Dict[str, Any]) -> Text:
    if item.get("type") == "pizza":
        size = item.get("size", "")
        pizza_type = item.get("pizza_type", "Pizza")
        toppings = item.get("toppings") or []
        toppings_text = f" (toppings: {', '.join(toppings)})" if toppings else ""
        return f"- {size} {pizza_type}{toppings_text}: €{item.get('price', 0.0):.2f}"
    return f"- {item.get('name', 'Drink')}: €{item.get('price', 0.0):.2f}"


def _extract_pickup_day(text: Text) -> Text:
    if not text:
        return ""
    match = re.search(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", text, re.IGNORECASE)
    return (match.group(1) or "").lower() if match else ""


def _is_replace_request(text: Text) -> bool:
    if not text:
        return False
    normalized = text.lower().strip()
    keywords = [
        "change it to",
        "change to",
        "replace with",
        "replace it with",
        "switch to",
        "make it",
        "instead",
    ]
    return any(k in normalized for k in keywords)


def _replace_last_pizza(
    size: Text,
    pizza_type: Text,
    toppings: List[Text],
) -> Dict[str, Any]:
    order = db.get_current_order()
    if not order:
        return {"success": False, "error": "No active order"}

    pizza_indices = [i for i, item in enumerate(order.get("items", [])) if item.get("type") == "pizza"]
    if not pizza_indices:
        return {"success": False, "error": "No pizza to replace"}

    replace_idx = pizza_indices[-1]
    removed_item = order["items"].pop(replace_idx)
    order["total"] = round(sum(item["price"] for item in order["items"]), 2)

    result = db.add_pizza_to_order(size, pizza_type, toppings)
    if result.get("success"):
        result["replaced"] = removed_item
        return result

    # Roll back removal if replacement failed.
    order["items"].insert(replace_idx, removed_item)
    order["total"] = round(sum(item["price"] for item in order["items"]), 2)
    return result


def _extract_pickup_time(text: Text) -> Text:
    if not text:
        return ""
    # Accept times like 14:00, 9:30, 09:30.
    match = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", text)
    if not match:
        return ""
    return f"{int(match.group(1)):02d}:{match.group(2)}"


def _format_business_hours() -> Text:
    return "\n".join([f"- {d.capitalize()}: {db.BUSINESS_HOURS[d]}" for d in WEEKDAYS])


def _format_menu_text() -> Text:
    menu = db.get_menu()

    pizza_text = "\n".join(
        [
            f"- {info['name']}"
            + (f" (€{info['discount']:.2f} discount available!)" if info["discount"] > 0 else "")
            for _, info in menu["pizzas"].items()
        ]
    )

    drinks_text = "\n".join([f"- {info['name']}: €{info['price']:.2f}" for _, info in menu["drinks"].items()])

    return (
        f"🍕 **Our Menu**\n\n"
        f"**Pizzas:**\n{pizza_text}\n\n"
        f"**Sizes:** Small €12 | Medium €14 | Large €18\n\n"
        f"**Drinks:**\n{drinks_text}"
    )


def _extract_current_toppings(tracker: Tracker) -> List[Text]:
    """Read topping entities from the current user message only."""
    entities = tracker.latest_message.get("entities", [])
    toppings = [
        (e.get("value") or "").strip().lower()
        for e in entities
        if e.get("entity") == "topping" and (e.get("value") or "").strip()
    ]
    return toppings


class ActionCreateOrder(Action):
    """Create a new order, or add pizza if order already exists."""

    def name(self) -> Text:
        return "action_create_order"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Create a new order and support batch parsing of pizzas/drinks from one message."""
        message_text = tracker.latest_message.get("text", "")
        pizza_orders = _extract_pizzas_from_text(message_text)
        drink_orders = _extract_drinks_from_text(message_text)

        existing_order = db.get_current_order()
        replace_mode = bool(existing_order) and _is_replace_request(message_text)
        if not existing_order:
            order_id = db.create_order()
            dispatcher.utter_message(
                text=f"Great! I've started a new order for you. Your order ID is: {order_id}"
            )

        added_lines: List[Text] = []
        errors: List[Text] = []

        for idx, (size, p_type, toppings) in enumerate(pizza_orders):
            should_replace = replace_mode and idx == 0
            result = _replace_last_pizza(size, p_type, toppings) if should_replace else db.add_pizza_to_order(size, p_type, toppings)
            if result["success"]:
                if should_replace:
                    added_lines.append("- Replaced previous pizza with " + _format_added_line(result["item"])[2:])
                else:
                    added_lines.append(_format_added_line(result["item"]))
            else:
                errors.append(result["error"])

        for drink in drink_orders:
            result = db.add_drink_to_order(drink)
            if result["success"]:
                added_lines.append(_format_added_line(result["item"]))
            else:
                errors.append(result["error"])

        current_order = db.get_current_order()
        if added_lines and current_order:
            dispatcher.utter_message(
                text=(
                    "Added to your order:\n"
                    + "\n".join(added_lines)
                    + f"\nCurrent order total: €{current_order['total']:.2f}"
                )
            )

        if errors:
            dispatcher.utter_message(text="Some items could not be added: " + "; ".join(errors))

        if not added_lines and not errors:
            dispatcher.utter_message(
                text=(
                    "Great, your order is open.\n\n"
                    f"{_format_menu_text()}\n\n"
                    "What pizza would you like? Please tell me size and type, for example: medium margherita."
                )
            )

        return []


class ActionAddPizza(Action):
    """Add a pizza to the current order."""

    def name(self) -> Text:
        return "action_add_pizza"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Add a pizza with specified size and type."""
        pizza_size = tracker.get_slot("pizza_size")
        pizza_type = tracker.get_slot("pizza_type")
        toppings = _extract_current_toppings(tracker)
        message_text = tracker.latest_message.get("text", "")

        if pizza_size:
            pizza_size = pizza_size.lower().strip()
        if pizza_type:
            pizza_type = _normalize_pizza_type(pizza_type)

        if not pizza_size or not pizza_type:
            dispatcher.utter_message(
                text="I need to know both the size and type of pizza you want. "
                "Sizes: small, medium, large. "
                "Types: margherita, marinara, hawaiian."
            )
            return []

        replace_mode = bool(db.get_current_order()) and _is_replace_request(message_text)
        result = _replace_last_pizza(pizza_size, pizza_type, toppings) if replace_mode else db.add_pizza_to_order(pizza_size, pizza_type, toppings)

        if result["success"]:
            item = result["item"]
            if replace_mode:
                message = f"Updated your pizza to {item['size']} {item['pizza_type']} for €{item['price']:.2f}"
            else:
                message = f"Added {item['size']} {item['pizza_type']} pizza to your order for €{item['price']:.2f}"
            if toppings:
                message += f" with toppings: {', '.join(toppings)}"
            message += f". Current order total: €{result['order_total']:.2f}"
            dispatcher.utter_message(text=message)
        else:
            dispatcher.utter_message(text=f"Error: {result['error']}")

        return []


class ActionAddDrink(Action):
    """Add a drink to the current order."""

    def name(self) -> Text:
        return "action_add_drink"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Add one or multiple drinks (and mixed items if present) from one message."""
        drink = tracker.get_slot("drink_type")
        message_text = tracker.latest_message.get("text", "")
        drink_orders = _extract_drinks_from_text(message_text)
        pizza_orders = _extract_pizzas_from_text(message_text)

        if not drink_orders and drink:
            drink_orders = [_normalize_drink_type(drink)]

        if not drink_orders and not pizza_orders:
            available_drinks = ", ".join(db.DRINKS.keys())
            dispatcher.utter_message(
                text=f"Please specify a drink. Available drinks: {available_drinks}"
            )
            return []

        added_lines: List[Text] = []
        errors: List[Text] = []

        for size, p_type, toppings in pizza_orders:
            result = db.add_pizza_to_order(size, p_type, toppings)
            if result["success"]:
                added_lines.append(_format_added_line(result["item"]))
            else:
                errors.append(result["error"])

        for drink_name in drink_orders:
            result = db.add_drink_to_order(drink_name)
            if result["success"]:
                added_lines.append(_format_added_line(result["item"]))
            else:
                errors.append(result["error"])

        current_order = db.get_current_order()
        if added_lines and current_order:
            dispatcher.utter_message(
                text=(
                    "Added to your order:\n"
                    + "\n".join(added_lines)
                    + f"\nCurrent order total: €{current_order['total']:.2f}"
                )
            )

        if errors:
            dispatcher.utter_message(text="Some items could not be added: " + "; ".join(errors))

        return []


class ActionCheckoutOrder(Action):
    """Checkout and finalize the current order."""

    def name(self) -> Text:
        return "action_checkout_order"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Finalize the order."""
        order = db.get_current_order()

        if not order or not order["items"]:
            dispatcher.utter_message(
                text="You don't have any items in your order yet. Would you like to add some pizzas or drinks?"
            )
            return []

        # If pickup schedule exists, finalize as pickup checkout to avoid losing reservation info.
        pickup_day = order.get("pickup_day")
        pickup_time = order.get("pickup_time")
        if pickup_day and pickup_time:
            check = db.is_time_within_business_hours(pickup_day, pickup_time)
            if not check.get("success") or not check.get("in_hours"):
                dispatcher.utter_message(
                    text=(
                        "Your saved pickup time is outside business hours. "
                        "Please provide a new pickup day/time within:\n"
                        f"{_format_business_hours()}"
                    )
                )
                return [SlotSet("awaiting_confirmation", False)]

            result = db.checkout_order()
            if result["success"]:
                pickup_order_id = f"{result['order_id']}-PICKUP"
                items_summary = "\n".join([_format_order_item_summary(item) for item in result["items"]])
                dispatcher.utter_message(
                    text=f"🛒 **Pickup Order Confirmed!**\n"
                    f"Pickup Order ID: **{pickup_order_id}**\n"
                    f"Pickup time: {pickup_day.capitalize()} at {pickup_time}\n"
                    f"Items:\n{items_summary}\n"
                    f"Total: €{result['total']:.2f}\n"
                    f"Your order will be ready for pickup in 30 minutes! "
                    f"Please bring your order ID: **{pickup_order_id}** when you arrive."
                )
                return [
                    SlotSet("order_id", pickup_order_id),
                    SlotSet("awaiting_confirmation", False),
                ]

            dispatcher.utter_message(text=f"Error: {result['error']}")
            return [SlotSet("awaiting_confirmation", False)]

        result = db.checkout_order()

        if result["success"]:
            items_summary = "\n".join([_format_order_item_summary(item) for item in result["items"]])
            dispatcher.utter_message(
                text=f"Order Confirmation!\n"
                f"Order ID: {result['order_id']}\n"
                f"Items:\n{items_summary}\n"
                f"Total: €{result['total']:.2f}\n"
                f"Your pizza will be ready for pickup in 30 minutes!"
            )
            return [
                SlotSet("order_id", result["order_id"]),
                SlotSet("awaiting_confirmation", False),
            ]
        else:
            dispatcher.utter_message(text=f"Error: {result['error']}")
            return [SlotSet("awaiting_confirmation", False)]


class ActionGetBusinessHours(Action):
    """Get business hours."""

    def name(self) -> Text:
        return "action_get_business_hours"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Get business hours for the shop."""
        day = tracker.get_slot("day_of_week")
        result = db.get_business_hours(day)

        if result["success"]:
            if day:
                dispatcher.utter_message(
                    text=f"On {result['day']}, we're open from {result['hours']}"
                )
            else:
                hours_text = "\n".join(
                    [f"{day.capitalize()}: {hours}" 
                     for day, hours in result["hours"].items()]
                )
                dispatcher.utter_message(
                    text=f"Here are our business hours:\n{hours_text}"
                )
        else:
            dispatcher.utter_message(text=f"Error: {result['error']}")

        return []


class ActionGetMenu(Action):
    """Get the pizza menu."""

    def name(self) -> Text:
        return "action_get_menu"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Show the menu."""
        dispatcher.utter_message(text=_format_menu_text())

        return []


class ActionShowOrderSummary(Action):
    """Show current order summary."""

    def name(self) -> Text:
        return "action_show_order_summary"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Show the current order."""
        order = db.get_current_order()

        if not order or not order["items"]:
            dispatcher.utter_message(
                text="Your order is empty. Would you like to add some pizzas or drinks?"
            )
            return []

        items_summary = "\n".join([_format_order_item_summary(item) for item in order["items"]])

        has_pickup_schedule = bool(order.get("pickup_day") and order.get("pickup_time"))

        dispatcher.utter_message(
            text=f"📋 **Current Order Summary**\n"
            f"Order ID: {order['id']}\n"
            f"Items:\n{items_summary}\n"
            f"Total: €{order['total']:.2f}"
            + (
                f"\nPickup: {order['pickup_day'].capitalize()} at {order['pickup_time']}"
                if order.get("pickup_day") and order.get("pickup_time")
                else ""
            )
            + (
                "\nWould you like to confirm this order now? Reply with yes/ok to confirm."
                if has_pickup_schedule
                else ""
            )
        )

        if has_pickup_schedule:
            return [SlotSet("awaiting_confirmation", True)]

        return [SlotSet("awaiting_confirmation", False)]


class ActionRemoveItem(Action):
    """Remove an item from the current order."""

    def name(self) -> Text:
        return "action_remove_item"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Remove the last occurrence of a named pizza or drink from the order."""
        # Try to get the item name from entities in the latest message
        pizza_type = next(
            (e["value"] for e in tracker.latest_message.get("entities", [])
             if e["entity"] == "pizza_type"), None
        )
        drink_type = next(
            (e["value"] for e in tracker.latest_message.get("entities", [])
             if e["entity"] == "drink_type"), None
        )
        item_name = pizza_type or drink_type

        if not item_name:
            dispatcher.utter_message(
                text="Which item would you like to remove? Please mention the pizza or drink name."
            )
            return []

        result = db.remove_item_from_order(item_name)

        if result["success"]:
            dispatcher.utter_message(
                text=f"Removed {item_name.capitalize()} from your order. "
                f"New total: \u20ac{result['order_total']:.2f}"
            )
        else:
            dispatcher.utter_message(text=f"Sorry, {result['error']}")

        return []


class ActionCheckoutPickup(Action):
    """Checkout with in-store pickup."""

    def name(self) -> Text:
        return "action_checkout_pickup"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Finalize the order with pickup identifier after pickup-time validation."""
        order = db.get_current_order()

        if not order or not order["items"]:
            dispatcher.utter_message(
                text="You don't have any items in your order yet. Would you like to add some pizzas or drinks?"
            )
            return []

        pickup_day = order.get("pickup_day")
        pickup_time = order.get("pickup_time")
        if not pickup_day or not pickup_time:
            dispatcher.utter_message(
                text=(
                    "Before confirming pickup, please provide your pickup day and time "
                    "(for example: sunday at 14:00).\n"
                    "Business hours:\n"
                    f"{_format_business_hours()}"
                )
            )
            return []

        check = db.is_time_within_business_hours(pickup_day, pickup_time)
        if not check.get("success") or not check.get("in_hours"):
            dispatcher.utter_message(
                text=(
                    "Your saved pickup time is outside business hours. "
                    "Please provide a new pickup day/time within:\n"
                    f"{_format_business_hours()}"
                )
            )
            return []

        result = db.checkout_order()

        if result["success"]:
            pickup_order_id = f"{result['order_id']}-PICKUP"
            items_summary = "\n".join([_format_order_item_summary(item) for item in result["items"]])
            dispatcher.utter_message(
                text=f"🛒 **Pickup Order Confirmed!**\n"
                f"Pickup Order ID: **{pickup_order_id}**\n"
                f"Pickup time: {pickup_day.capitalize()} at {pickup_time}\n"
                f"Items:\n{items_summary}\n"
                f"Total: €{result['total']:.2f}\n"
                f"Your order will be ready for pickup in 30 minutes! "
                f"Please bring your order ID: **{pickup_order_id}** when you arrive."
            )
            return [SlotSet("order_id", pickup_order_id)]
        else:
            dispatcher.utter_message(text=f"Error: {result['error']}")
            return []


class ActionSetPickupTime(Action):
    """Set and validate pickup day/time in the current order."""

    def name(self) -> Text:
        return "action_set_pickup_time"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        message_text = tracker.latest_message.get("text", "")
        pickup_day = tracker.get_slot("day_of_week") or _extract_pickup_day(message_text)
        pickup_time = tracker.get_slot("pickup_time") or _extract_pickup_time(message_text)

        if pickup_day and not pickup_time:
            dispatcher.utter_message(
                text=(
                    f"You chose {pickup_day.capitalize()}. What time would you like to pick up? "
                    "Please use HH:MM, for example 14:00.\n"
                    "Business hours:\n"
                    f"{_format_business_hours()}"
                )
            )
            return [SlotSet("day_of_week", pickup_day)]

        if not pickup_day or not pickup_time:
            dispatcher.utter_message(
                text=(
                    "Please provide pickup day and time, for example: sunday at 14:00.\n"
                    "Business hours:\n"
                    f"{_format_business_hours()}"
                )
            )
            return []

        result = db.set_pickup_schedule(pickup_day, pickup_time)
        if result.get("success"):
            dispatcher.utter_message(
                text=(
                    f"Great, pickup time saved: {result['day'].capitalize()} at {result['time']}.\n"
                    "If you confirm the order now, you can pick it up in 30 minutes."
                )
            )
            return [
                SlotSet("day_of_week", result["day"]),
                SlotSet("pickup_time", result["time"]),
                SlotSet("awaiting_confirmation", True),
            ]

        if result.get("error") == "outside_business_hours":
            dispatcher.utter_message(
                text=(
                    f"{result['day'].capitalize()} at {result['time']} is outside business hours "
                    f"({result['hours']}). Please provide a new pickup time.\n"
                    "Business hours:\n"
                    f"{_format_business_hours()}"
                )
            )
            return []

        dispatcher.utter_message(
            text=(
                f"Couldn't save pickup time: {result.get('error', 'unknown error')}.\n"
                "Please provide a valid time in HH:MM format, for example: sunday at 14:00."
            )
        )
        return []


class ActionHandleOrderConfirmation(Action):
    """Handle yes/ok confirmation after summary or pickup-time setup."""

    def name(self) -> Text:
        return "action_handle_order_confirmation"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        awaiting = bool(tracker.get_slot("awaiting_confirmation"))
        if not awaiting:
            dispatcher.utter_message(
                text="If you'd like to place your order, you can say 'checkout' or 'checkout with pickup'."
            )
            return []

        return ActionCheckoutOrder().run(dispatcher, tracker, domain)


class ActionHandleOrderDenial(Action):
    """Handle no/cancel when confirmation is pending."""

    def name(self) -> Text:
        return "action_handle_order_denial"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        awaiting = bool(tracker.get_slot("awaiting_confirmation"))
        if awaiting:
            dispatcher.utter_message(
                text="No problem. You can continue editing your order, or tell me a new pickup time."
            )
            return [SlotSet("awaiting_confirmation", False)]

        dispatcher.utter_message(text="Okay. Let me know what you'd like to do next.")
        return []
