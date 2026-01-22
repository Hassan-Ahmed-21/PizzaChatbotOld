from database import init_db, populate_menu_from_json, get_db, Menu, Order
import os
import json

# Ensure DB exists (simulate app startup)
if not os.path.exists('restaurant.db'):
    print("Initializing DB...")
    init_db()
    populate_menu_from_json('knowledgebased.json')

# Check Menu
session = next(get_db())
count = session.query(Menu).count()
print(f"Menu Items Count: {count}")

items = session.query(Menu).limit(5).all()
print("Sample Items:")
for i in items:
    print(f"- {i.name} ({i.category})")

# Check Orders
order_count = session.query(Order).count()
print(f"Order Count: {order_count}")

# Verify Deal
deal = session.query(Menu).filter(Menu.category == 'Deals').first()
if deal:
    print(f"Deal found: {deal.name} - ${deal.price}")

print("Verification complete.")
