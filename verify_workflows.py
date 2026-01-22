"""
Standalone test for workflow logic.
This copies the core logic from app.py to verify without Streamlit/model dependencies.
"""

# Simulated database module
class MockDatabase:
    order_counter = 100
    
    @staticmethod
    def add_order(cart, total, user_info):
        MockDatabase.order_counter += 1
        return MockDatabase.order_counter

database = MockDatabase()

# Core function copied from app.py (just the relevant parts)
def process_order_intent(query, cart, pending_item=None, awaiting_checkout=False, workflow_mode=None):
    query = query.lower()
    
    # Handle Checkout Flow
    if awaiting_checkout:
        state = awaiting_checkout
        
        if state == "SELECT_SERVICE":
            # If workflow mode is set, skip selection logic where possible
            if workflow_mode == "Order": # Delivery
                 return "Okay, Delivery! Please provide your delivery address.", None, "WAITING_ADDRESS"
            elif workflow_mode == "Take Away": # Pickup
                 total = sum(item['price'] for item in cart)
                 order_id = database.add_order(cart, total, user_info={"type": "Pickup"})
                 cart.clear()
                 return f"Great! Your Pickup order #{order_id} has been placed. It will be ready in 20 minutes.", None, "CLEAR_CHECKOUT"
            
            # Default / Fallback Logic
            if "delivery" in query:
                return "Okay, Delivery! Please provide your delivery address.", None, "WAITING_ADDRESS"
            elif "pickup" in query or "takeaway" in query or "carryout" in query:
                total = sum(item['price'] for item in cart)
                order_id = database.add_order(cart, total, user_info={"type": "Pickup"})
                cart.clear()
                return f"Great! Your Pickup order #{order_id} has been placed. It will be ready in 20 minutes.", None, "CLEAR_CHECKOUT"
            elif "cancel" in query:
                return "Checkout cancelled.", None, "CLEAR_CHECKOUT"
            else:
                return "Would you like **Delivery** or **Pickup**?", None, "SELECT_SERVICE"

    # Check for "checkout"
    if "checkout" in query or "bill" in query or "total" in query:
        if not cart:
            return "Your cart is empty. Would you like to order something?", None, False
        total = sum(item['price'] for item in cart)
        cart_list = "\n".join([f"- {item['name']} ({item.get('size', 'Regular')}): ${item['price']}" for item in cart])
        
        # Check workflow
        if workflow_mode == "Order": # Delivery
            return f"Here is your order:\n{cart_list}\n\nTotal: ${total:.2f}\n\nProceeding to Delivery. Please provide your address.", None, "WAITING_ADDRESS"
        elif workflow_mode == "Take Away": # Pickup
             order_id = database.add_order(cart, total, user_info={"type": "Pickup"})
             cart.clear()
             return f"Here is your order:\n{cart_list}\n\nTotal: ${total:.2f}\n\nGreat! Your Pickup order #{order_id} has been placed.", None, "CLEAR_CHECKOUT"
        
        return f"Here is your order:\n{cart_list}\n\nTotal: ${total:.2f}\n\nWould you like **Delivery** or **Pickup**?", None, "SELECT_SERVICE"

    return None, None, False


def test_workflows():
    print("=" * 50)
    print("Testing Workflow Logic")
    print("=" * 50)
    
    all_passed = True
    
    # Test 1: Order (Delivery) Workflow
    print("\n[Test 1] Order (Delivery) Workflow - Checkout")
    cart = [{"name": "Pizza", "price": 10.0, "size": "Regular"}]
    workflow_mode = "Order"
    query = "checkout"
    
    response, pending, checkout = process_order_intent(query, cart, None, False, workflow_mode)
    
    print(f"  Query: '{query}'")
    print(f"  Workflow: {workflow_mode}")
    print(f"  Response: {response[:60]}...")
    print(f"  Checkout State: {checkout}")
    
    if checkout == "WAITING_ADDRESS" and "Delivery" in response:
        print("  [PASS]")
    else:
        print("  [FAIL]")
        all_passed = False

    # Test 2: Take Away (Pickup) Workflow
    print("\n[Test 2] Take Away (Pickup) Workflow - Checkout")
    cart = [{"name": "Pizza", "price": 10.0, "size": "Regular"}]
    workflow_mode = "Take Away"
    query = "checkout"
    
    response, pending, checkout = process_order_intent(query, cart, None, False, workflow_mode)
    
    print(f"  Query: '{query}'")
    print(f"  Workflow: {workflow_mode}")
    print(f"  Response: {response[:60]}...")
    print(f"  Checkout State: {checkout}")
    
    if checkout == "CLEAR_CHECKOUT" and "Pickup" in response and "placed" in response:
         print("  [PASS]")
    else:
         print("  [FAIL]")
         all_passed = False

    # Test 3: Default (No Workflow)
    print("\n[Test 3] Default (No Workflow) - Checkout")
    cart = [{"name": "Pizza", "price": 10.0, "size": "Regular"}]
    workflow_mode = None
    query = "checkout"
    
    response, pending, checkout = process_order_intent(query, cart, None, False, workflow_mode)
    
    print(f"  Query: '{query}'")
    print(f"  Workflow: {workflow_mode}")
    print(f"  Response: {response[:60]}...")
    print(f"  Checkout State: {checkout}")
    
    if checkout == "SELECT_SERVICE":
        print("  [PASS]")
    else:
        print("  [FAIL]")
        all_passed = False

    # Test 4: SELECT_SERVICE with Order workflow (should skip to address)
    print("\n[Test 4] SELECT_SERVICE State with Order workflow")
    cart = [{"name": "Pizza", "price": 10.0, "size": "Regular"}]
    workflow_mode = "Order"
    query = "anything"  # Doesn't matter, workflow takes precedence
    
    response, pending, checkout = process_order_intent(query, cart, None, "SELECT_SERVICE", workflow_mode)
    
    print(f"  Query: '{query}'")
    print(f"  Workflow: {workflow_mode}")
    print(f"  State: SELECT_SERVICE")
    print(f"  Response: {response}")
    print(f"  Checkout State: {checkout}")
    
    if checkout == "WAITING_ADDRESS":
        print("  [PASS]")
    else:
        print("  [FAIL]")
        all_passed = False

    print("\n" + "=" * 50)
    if all_passed:
        print("ALL TESTS PASSED!")
    else:
        print("SOME TESTS FAILED!")
    print("=" * 50)
    
    return all_passed

if __name__ == "__main__":
    test_workflows()

