"""Pizza Shop prompt templates."""

# Example Jinja2 template for order confirmation
ORDER_CONFIRMATION = """
Order #{{ order_id }} Confirmation
================================
Items:
{% for item in items %}
- {{ item.name }}: €{{ item.price }}
{% endfor %}

Total: €{{ total }}
Estimated Pickup Time: 30 minutes
"""

# Example Jinja2 template for menu display
MENU_TEMPLATE = """
🍕 Pizza Shop Menu

**Sizes:**
{% for size, price in sizes.items() %}
- {{ size }}: €{{ price }}
{% endfor %}

**Pizzas:**
{% for pizza, discount in pizzas.items() %}
- {{ pizza }}{% if discount > 0 %} (€{{ discount }} discount){% endif %}
{% endfor %}

**Drinks:**
{% for drink, price in drinks.items() %}
- {{ drink }}: €{{ price }}
{% endfor %}
"""
