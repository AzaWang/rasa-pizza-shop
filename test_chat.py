#!/usr/bin/env python3
"""Test script for the pizza shop chatbot."""
import json
import urllib.request

BASE = "http://localhost:5005/webhooks/rest/webhook"

def send(msg, sender="test_v3"):
    data = json.dumps({"sender": sender, "message": msg}).encode()
    req = urllib.request.Request(BASE, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        resp = json.loads(r.read())
    print(f"\nUSER: {msg}")
    if resp:
        for m in resp:
            print(f"BOT:  {m.get('text','')}")
    else:
        print("BOT:  [no response]")

# === MAIN ORDER FLOW ===
print("\n" + "="*60)
print("PHASE 1: 问候 + 菜单询问")
print("="*60)
send("Hello!", "test_v3")
send("What kind of pizzas do you have?", "test_v3")
send("Show me the menu", "test_v3")

print("\n" + "="*60)
print("PHASE 2: 定制 + 配料 + 饮品询问")
print("="*60)
send("Can I customize my pizza?", "test_v3")
send("What toppings can I add?", "test_v3")
send("Can I order drinks?", "test_v3")

print("\n" + "="*60)
print("PHASE 3: 点单 3 披萨 + 3 饮品")
print("="*60)
send("I want to order", "test_v3")
send("Small Margherita", "test_v3")
send("Medium Marinara", "test_v3")
send("Large Hawaiian", "test_v3")
send("Orange juice", "test_v3")
send("Cola", "test_v3")
send("Sprite", "test_v3")

print("\n" + "="*60)
print("PHASE 4: 折扣 + 账单 + 确认")
print("="*60)
send("Do you have any discounts?", "test_v3")
send("What is the final total price?", "test_v3")
send("Yes, confirm my order", "test_v3")

print("\n" + "="*60)
print("PHASE 5: 营业时间")
print("="*60)
send("What are your opening hours?", "test_v3")

# === PICKUP FLOW (separate session) ===
print("\n" + "="*60)
print("PHASE 6: 自取流程 (新会话)")
print("="*60)
send("Hello!", "test_pickup")
send("I want to order", "test_pickup")
send("Small Margherita", "test_pickup")
send("Cola", "test_pickup")
send("Can I pick up my order at the store?", "test_pickup")
send("What are your opening hours?", "test_pickup")
send("I will pick it up on Saturday", "test_pickup")
send("Checkout with pickup", "test_pickup")

