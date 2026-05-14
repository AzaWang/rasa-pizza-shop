"""In-memory database for Pizza Shop Assistant."""

import json
import uuid
from typing import Dict, List, Optional
from datetime import datetime


class PizzaShopDatabase:
    """In-memory database for pizza orders and shop information."""

    # Pizza menu with prices
    PIZZA_TYPES = {
        "margherita": {"name": "Margherita", "discount": 2.0},
        "marinara": {"name": "Marinara", "discount": 0.0},
        "hawaiian": {"name": "Hawaiian", "discount": 0.0},
    }

    SIZES = {
        "small": {"name": "Small", "price": 12.0},
        "medium": {"name": "Medium", "price": 14.0},
        "large": {"name": "Large", "price": 18.0},
    }

    # Drinks menu
    DRINKS = {
        "cola": {"name": "Cola", "price": 2.5},
        "sprite": {"name": "Sprite", "price": 2.5},
        "fanta_orange": {"name": "Fanta Orange", "price": 2.5},
        "water": {"name": "Water", "price": 1.5},
        "juice": {"name": "Juice", "price": 3.0},
        "beer": {"name": "Beer", "price": 4.0},
        "wine": {"name": "Wine", "price": 5.0},
    }

    # Shop information
    BUSINESS_HOURS = {
        "monday": "11:00 - 23:00",
        "tuesday": "11:00 - 23:00",
        "wednesday": "11:00 - 23:00",
        "thursday": "11:00 - 23:00",
        "friday": "11:00 - 00:00",
        "saturday": "11:00 - 00:00",
        "sunday": "12:00 - 23:00",
    }

    def __init__(self):
        """Initialize the database."""
        self.orders: Dict[str, Dict] = {}
        self.current_order: Optional[Dict] = None

    def create_order(self) -> str:
        """Create a new order and return order ID."""
        order_id = str(uuid.uuid4())[:8].upper()
        self.current_order = {
            "id": order_id,
            "items": [],
            "total": 0.0,
            "pickup_day": None,
            "pickup_time": None,
            "timestamp": datetime.now().isoformat(),
        }
        return order_id

    @staticmethod
    def _time_to_minutes(time_str: str) -> int:
        """Convert HH:MM string to minutes from midnight."""
        hour_str, minute_str = time_str.split(":")
        return int(hour_str) * 60 + int(minute_str)

    def is_time_within_business_hours(self, day: str, time_str: str) -> Dict:
        """Validate whether a given day/time is within business hours."""
        if not day or not time_str:
            return {"success": False, "error": "Day and time are required"}

        day_key = day.lower().strip()
        if day_key not in self.BUSINESS_HOURS:
            return {"success": False, "error": f"Day '{day}' not found"}

        try:
            target_minutes = self._time_to_minutes(time_str)
        except ValueError:
            return {"success": False, "error": "Time must be in HH:MM format"}

        open_str, close_str = [x.strip() for x in self.BUSINESS_HOURS[day_key].split("-")]
        open_minutes = self._time_to_minutes(open_str)
        close_minutes = self._time_to_minutes(close_str)

        # Handle overnight closing time such as 00:00.
        if close_minutes <= open_minutes:
            in_hours = target_minutes >= open_minutes or target_minutes <= close_minutes
        else:
            in_hours = open_minutes <= target_minutes <= close_minutes

        return {
            "success": True,
            "day": day_key,
            "time": time_str,
            "in_hours": in_hours,
            "hours": self.BUSINESS_HOURS[day_key],
        }

    def set_pickup_schedule(self, day: str, time_str: str) -> Dict:
        """Set pickup day/time for current order if within business hours."""
        if not self.current_order:
            self.create_order()

        validation = self.is_time_within_business_hours(day, time_str)
        if not validation.get("success"):
            return validation

        if not validation.get("in_hours"):
            return {
                "success": False,
                "error": "outside_business_hours",
                "day": validation["day"],
                "time": validation["time"],
                "hours": validation["hours"],
            }

        self.current_order["pickup_day"] = validation["day"]
        self.current_order["pickup_time"] = validation["time"]
        return {
            "success": True,
            "day": validation["day"],
            "time": validation["time"],
            "hours": validation["hours"],
        }

    def add_pizza_to_order(
        self,
        size: str,
        pizza_type: str,
        toppings: Optional[List[str]] = None,
    ) -> Dict:
        """Add a pizza to the current order."""
        if not self.current_order:
            self.create_order()

        size = size.lower()
        pizza_type = pizza_type.lower()

        if size not in self.SIZES:
            return {"success": False, "error": f"Size '{size}' not available"}

        if pizza_type not in self.PIZZA_TYPES:
            return {"success": False, "error": f"Pizza type '{pizza_type}' not available"}

        price = self.SIZES[size]["price"]
        discount = self.PIZZA_TYPES[pizza_type]["discount"]
        final_price = price - discount

        item = {
            "type": "pizza",
            "size": self.SIZES[size]["name"],
            "pizza_type": self.PIZZA_TYPES[pizza_type]["name"],
            "toppings": toppings or [],
            "price": final_price,
        }

        self.current_order["items"].append(item)
        self.current_order["total"] = round(
            sum(item["price"] for item in self.current_order["items"]), 2
        )

        return {
            "success": True,
            "item": item,
            "order_total": self.current_order["total"],
        }

    def add_drink_to_order(self, drink: str) -> Dict:
        """Add a drink to the current order."""
        if not self.current_order:
            self.create_order()

        drink = drink.lower()

        if drink not in self.DRINKS:
            return {"success": False, "error": f"Drink '{drink}' not available"}

        drink_info = self.DRINKS[drink]
        item = {
            "type": "drink",
            "name": drink_info["name"],
            "price": drink_info["price"],
        }

        self.current_order["items"].append(item)
        self.current_order["total"] = round(
            sum(item["price"] for item in self.current_order["items"]), 2
        )

        return {
            "success": True,
            "item": item,
            "order_total": self.current_order["total"],
        }

    def get_current_order(self) -> Optional[Dict]:
        """Get the current order."""
        return self.current_order

    def remove_item_from_order(self, item_name: str, remove_all: bool = False) -> Dict:
        """Remove one (or all) occurrence(s) of a named item from the current order."""
        if not self.current_order or not self.current_order["items"]:
            return {"success": False, "error": "No items in order"}

        name_lower = item_name.lower().strip()
        # Find matching indices (match pizza_type or drink name)
        matches = [
            i for i, it in enumerate(self.current_order["items"])
            if name_lower in (it.get("pizza_type") or it.get("name") or "").lower()
        ]

        if not matches:
            return {"success": False, "error": f"'{item_name}' not found in your order"}

        # Remove all occurrences or just the last one
        if remove_all:
            for i in reversed(matches):
                self.current_order["items"].pop(i)
        else:
            self.current_order["items"].pop(matches[-1])

        self.current_order["total"] = round(
            sum(it["price"] for it in self.current_order["items"]), 2
        )
        return {
            "success": True,
            "removed": item_name,
            "order_total": self.current_order["total"],
        }

    def checkout_order(self) -> Dict:
        """Finalize the current order and return order details."""
        if not self.current_order or not self.current_order["items"]:
            return {"success": False, "error": "No items in order"}

        order_id = self.current_order["id"]
        self.orders[order_id] = self.current_order.copy()

        order_summary = {
            "success": True,
            "order_id": order_id,
            "items": self.current_order["items"],
            "total": self.current_order["total"],
            "message": f"Your order {order_id} has been placed. Please pick it up in 30 minutes!",
        }

        self.current_order = None
        return order_summary

    def get_business_hours(self, day: Optional[str] = None) -> Dict:
        """Get business hours for a specific day or all days."""
        if day:
            day = day.lower()
            if day in self.BUSINESS_HOURS:
                return {
                    "success": True,
                    "day": day.capitalize(),
                    "hours": self.BUSINESS_HOURS[day],
                }
            else:
                return {"success": False, "error": f"Day '{day}' not found"}

        return {"success": True, "hours": self.BUSINESS_HOURS}

    def get_menu(self) -> Dict:
        """Get the complete menu."""
        return {
            "pizzas": self.PIZZA_TYPES,
            "sizes": self.SIZES,
            "drinks": self.DRINKS,
        }

    def get_order_history(self) -> List[Dict]:
        """Get all orders."""
        return list(self.orders.values())


# Global database instance
db = PizzaShopDatabase()
