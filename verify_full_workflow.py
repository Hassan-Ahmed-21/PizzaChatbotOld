from database import add_order, get_all_orders, init_db, Order, get_db
import json
import os

# Ensure DB exists
if not os.path.exists('restaurant.db'):
    init_db()

print("Testing Order Persistence...")

# Test 1: Pickup Order
print("1. Creating Pickup Order...")
cart_pickup = [{"name": "Margherita", "price": 10.99, "size": "Medium"}]
id_pickup = add_order(cart_pickup, 10.99, user_info={"type": "Pickup"})
print(f"   -> Pickup Order Created: {id_pickup}")

# Test 2: Delivery Order with Address
print("2. Creating Delivery Order...")
cart_delivery = [{"name": "Pepperoni", "price": 12.99, "size": "Large"}]
address = "123 Pizza Street, Cheese City"
id_delivery = add_order(cart_delivery, 12.99, user_info={"type": "Delivery", "address": address})
print(f"   -> Delivery Order Created: {id_delivery}")

# Verify in DB
print("3. Verifying Orders in Database...")
orders = get_all_orders()
found_pickup = False
found_delivery = False

for o in orders:
    details = json.loads(o.user_detail)
    if o.order_id == id_pickup:
        print(f"   [OK] Found Pickup Order: {details}")
        if details.get('type') == 'Pickup': found_pickup = True
        
    if o.order_id == id_delivery:
        print(f"   [OK] Found Delivery Order: {details}")
        if details.get('type') == 'Delivery' and details.get('address') == address: found_delivery = True

if found_pickup and found_delivery:
    print("\nSUCCESS: Both workflows (Pickup & Delivery) persisted correctly to DB.")
else:
    print("\nFAILURE: Could not verify one or both orders.")
