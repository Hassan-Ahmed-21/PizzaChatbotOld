import streamlit as st
import json
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
import re
import os

# Custom modules
import database
import dashboard

# Initialize Database
if not os.path.exists(database.DB_FILE):
    database.init_db()
    database.populate_menu_from_json('knowledgebased.json')

# Load Knowledge Base (Policies/Store Info still from JSON for now, Menu from DB)
def load_knowledge_base():
    with open('knowledgebased.json', 'r') as f:
        return json.load(f)

kb = load_knowledge_base()

# Fetch menu from DB
menu_items_db = database.get_menu_items_as_dict()

# Flatten menu for easy lookup (using DB items)
def flatten_menu(menu_dict):
    items = {}
    for key, item in menu_dict.items(): # menu_dict has keys as lower names already from helper
        items[key] = item
    return items

menu_items = flatten_menu(menu_items_db)

# Load Model
@st.cache_resource
def load_model():
    tokenizer = AutoTokenizer.from_pretrained("microsoft/DialoGPT-medium")
    model = AutoModelForCausalLM.from_pretrained("microsoft/DialoGPT-medium")
    return tokenizer, model

tokenizer, model = load_model()

# Helper function to find policy info
def get_policy_response(query):
    query = query.lower()
    if "return" in query:
        return kb['policies']['returns']
    elif "refund" in query:
        return kb['policies']['refunds']
    elif "cancellation" in query:
        return kb['policies']['cancellation']
    elif "shipping" in query: 
        return kb['policies']['shipping']
    
    # Store Info / Capacity Check
    if "hall" in query or "capacity" in query or "seats" in query or "sitting" in query or "big" in query:
        if "hall" in query or "store" in query or "place" in query or "capacity" in query or "seats" in query:
             return kb['store_info'].get('seating_capacity', "We have a comfortable dining area.")
    
    # Booking / Reservation Check
    if "booking" in query or "reservation" in query or "table" in query or "book" in query:
        match = re.search(r'(\d+)', query)
        if match:
            num_people = int(match.group(1))
            if num_people <= 50:
                return f"I've noted your booking for {num_people} people! 🗓️ We look forward to seeing you. Is there anything else I can help with? 🍕"
            else:
                return f"I'm sorry, but our hall only seats up to 50 people. We cannot accommodate {num_people} people at this time. 😔"
        else:
            return "I can help with that! How many people would you like to book a table for? 🗓️"

    # Service Options Check
    service_options = [opt.lower() for opt in kb['store_info'].get('service_options', [])]
    
    if "dine in" in query or "dining in" in query:
        if "dining in" in service_options:
            return "Yes, we offer Dining In! 🍽️ Come visit us!"
        else:
            return "I'm sorry, we currently do not offer Dining In."
            
    if "takeaway" in query or "take out" in query or "carry out" in query:
        if "takeaway" in service_options:
            return "Yes, we offer Takeaway! 🛍️ You can pick up your order."
        else:
            return "I'm sorry, we currently do not offer Takeaway."
            
    if "delivery" in query:
        if "delivery" in service_options:
            return f"Yes, we offer Delivery! 🚗 {kb['policies']['shipping']}"
        else:
            return "I'm sorry, we currently do not offer Delivery."

    return None

# Order Management Logic
# Order Management Logic
def process_order_intent(query, cart, pending_item=None, awaiting_checkout=False, workflow_mode=None):
    query = query.lower()
    response = ""
    
    
    # 0. Handle Pending Item
    if pending_item:
        matched_size = None
        available_sizes = pending_item['sizes'].keys() if pending_item['sizes'] else []
        
        for size_key in available_sizes:
            if size_key.lower() in query:
                matched_size = size_key
                break
        
        if not matched_size and available_sizes: # Fallback size matching
             if "small" in query and "Small" in available_sizes: matched_size = "Small"
             elif "medium" in query and "Medium" in available_sizes: matched_size = "Medium"
             elif "large" in query and "Large" in available_sizes: matched_size = "Large"

        if matched_size:
            price = pending_item['sizes'][matched_size]
            cart_item = {
                "name": pending_item['name'],
                "price": price,
                "size": matched_size
            }
            cart.append(cart_item)
            return f"Added {matched_size} {pending_item['name']} to your cart! 🛒 Anything else?", "CLEAR_PENDING", False
        else:
            # If no sizes are available (should have been handled, but safely check)
            if not available_sizes:
                 cart_item = {
                    "name": pending_item['name'],
                    "price": pending_item['price'],
                    "size": "Regular"
                }
                 cart.append(cart_item)
                 return f"Added {pending_item['name']} to your cart! 🛒 Anything else?", "CLEAR_PENDING", False

            if "cancel" in query:
                return "Cancelled adding item. What else can I do for you? 🍕", "CLEAR_PENDING", False
            return f"Please select a valid size for {pending_item['name']}: {', '.join(available_sizes)}", "KEEP_PENDING", False

    # 0.5 Handle Checkout Flow
    if awaiting_checkout:
        # State: SELECT_SERVICE -> ADDRESS -> CONFIRM
        state = awaiting_checkout
        
        if state == "SELECT_SERVICE":
            # If workflow mode is set, skip selection logic where possible
            if workflow_mode == "Order": # Delivery
                 return "Okay, Delivery! 🚗 Please provide your delivery address.", None, "WAITING_ADDRESS"
            elif workflow_mode == "Take Away": # Pickup
                 total = sum(item['price'] for item in cart)
                 order_id = database.add_order(cart, total, user_info={"type": "Pickup"})
                 cart.clear()
                 return f"Great! Your Pickup order #{order_id} has been placed. It will be ready in 20 minutes. 🍕", None, "CLEAR_CHECKOUT"
            
            # Default / Fallback Logic
            if "delivery" in query:
                return "Okay, Delivery! 🚗 Please provide your delivery address.", None, "WAITING_ADDRESS"
            elif "pickup" in query or "takeaway" in query or "carryout" in query:
                # Immediate confirm for pickup
                total = sum(item['price'] for item in cart)
                order_id = database.add_order(cart, total, user_info={"type": "Pickup"})
                cart.clear()
                return f"Great! Your Pickup order #{order_id} has been placed. It will be ready in 20 minutes. 🍕", None, "CLEAR_CHECKOUT"
            elif "cancel" in query:
                return "Checkout cancelled. 🍕", None, "CLEAR_CHECKOUT"
            else:
                return "Would you like **Delivery** or **Pickup**?", None, "SELECT_SERVICE"
                
        elif state == "WAITING_ADDRESS":
            if "cancel" in query:
                return "Checkout cancelled. 🍕", None, "CLEAR_CHECKOUT"
            
            # Treat query as address
            address = query
            total = sum(item['price'] for item in cart)
            order_id = database.add_order(cart, total, user_info={"type": "Delivery", "address": address})
            cart.clear()
            return f"Thank you! Your Delivery order #{order_id} to '{address}' has been placed. 🍕🚗", None, "CLEAR_CHECKOUT"

    # 1. Check for "menu" or "yes" (Contextual)
    if "menu" in query or (query.strip() == "yes" and not awaiting_checkout):
        # Generate menu text dynamically from DB items
        menu_text = "Here is our menu:\n\n"
        
        # Group by category
        categories = {}
        for item in menu_items.values():
            cat = item['category']
            if cat not in categories:
                categories[cat] = []
            categories[cat].append(item)
            
        for cat, items in categories.items():
            menu_text += f"**{cat}:**\n"
            for item in items:
                menu_text += f"- {item['name']}\n"
            menu_text += "\n"
            
        menu_text += "What would you like? 🍕"
        return menu_text, None, False

    # 2. Check for "checkout"
    if "checkout" in query or "bill" in query or "total" in query:
        if not cart:
            return "Your cart is empty. Would you like to order something? 🍕", None, False
        total = sum(item['price'] for item in cart)
        cart_list = "\n".join([f"- {item['name']} ({item.get('size', 'Regular')}): ${item['price']}" for item in cart])
        
        # Check workflow
        if workflow_mode == "Order": # Delivery
            return f"Here is your order:\n{cart_list}\n\nTotal: ${total:.2f}\n\nProceeding to Delivery. Please provide your address. 🚗", None, "WAITING_ADDRESS"
        elif workflow_mode == "Take Away": # Pickup
             # Immediate checkout
             order_id = database.add_order(cart, total, user_info={"type": "Pickup"})
             cart.clear()
             return f"Here is your order:\n{cart_list}\n\nTotal: ${total:.2f}\n\nGreat! Your Pickup order #{order_id} has been placed. 🍕", None, "CLEAR_CHECKOUT"
        
        return f"Here is your order:\n{cart_list}\n\nTotal: ${total:.2f}\n\nWould you like **Delivery** or **Pickup**? 🍕", None, "SELECT_SERVICE"

    # 3. Check for "No" and polite declines
    negative_responses = ["no", "nothing", "that's all", "thats all", "done", "nope", "no please", "no thanks", "no thank you", "no thankyou", "i'm good", "im good", "all good"]
    if query.strip() in negative_responses or query.strip().startswith("no "):
        if cart:
             # Trigger checkout flow on "done"
            total = sum(item['price'] for item in cart)
            cart_list = "\n".join([f"- {item['name']} ({item.get('size', 'Regular')}): ${item['price']}" for item in cart])
            
            if workflow_mode == "Order":
                 return f"Great! Here is your final order:\n{cart_list}\n\nTotal: ${total:.2f}\n\nProceeding to Delivery. Please provide your address. 🚗", None, "WAITING_ADDRESS"
            elif workflow_mode == "Take Away":
                 order_id = database.add_order(cart, total, user_info={"type": "Pickup"})
                 cart.clear()
                 return f"Great! Here is your final order:\n{cart_list}\n\nTotal: ${total:.2f}\n\nYour Pickup order #{order_id} has been placed. 🍕", None, "CLEAR_CHECKOUT"

            return f"Great! Here is your final order:\n{cart_list}\n\nTotal: ${total:.2f}\n\nWould you like **Delivery** or **Pickup**? 🍕", None, "SELECT_SERVICE"
        else:
            return "Thank you for visiting! Have a great day! 🍕😊", None, False

    # 4. Check for "add" intent - Find ALL items in query
    found_items = []
    for name, item in menu_items.items():
        if name in query:
            found_items.append(item)
    
    if found_items:
        # Check for remove intent first
        if "remove" in query or "delete" in query:
            removed = []
            for found_item in found_items:
                for i, cart_item in enumerate(cart):
                    if cart_item['name'] == found_item['name']:
                        cart.pop(i)
                        removed.append(found_item['name'])
                        break
            if removed:
                return f"Removed {', '.join(removed)} from your cart.", None, False
            return f"Those items were not in your cart.", None, False
        
        # Add items to cart
        added_items = []
        pending_item_for_size = None
        
        for found_item in found_items:
            if found_item['sizes']:
                available_sizes = list(found_item['sizes'].keys())
                matched_size = None
                
                # Check for size keywords in query
                for size_key in available_sizes:
                    if size_key.lower() in query:
                        matched_size = size_key
                        break
                
                # Fallback size matching
                if not matched_size:
                    if "small" in query and "Small" in available_sizes: matched_size = "Small"
                    elif "medium" in query and "Medium" in available_sizes: matched_size = "Medium"
                    elif "large" in query and "Large" in available_sizes: matched_size = "Large"
                    # Check for piece counts (for starters)
                    elif "5 pcs" in query and "5 pcs" in available_sizes: matched_size = "5 pcs"
                    elif "10 pcs" in query and "10 pcs" in available_sizes: matched_size = "10 pcs"
                    elif "6 pcs" in query and "6 pcs" in available_sizes: matched_size = "6 pcs"
                    elif "12 pcs" in query and "12 pcs" in available_sizes: matched_size = "12 pcs"
                    elif "18 pcs" in query and "18 pcs" in available_sizes: matched_size = "18 pcs"
                    elif "4 pcs" in query and "4 pcs" in available_sizes: matched_size = "4 pcs"
                    elif "single" in query and "Single" in available_sizes: matched_size = "Single"
                    elif "family" in query and "Family Size" in available_sizes: matched_size = "Family Size"
                
                if matched_size:
                    price = found_item['sizes'][matched_size]
                    cart.append({
                        "name": found_item['name'],
                        "price": price,
                        "size": matched_size
                    })
                    added_items.append(f"{matched_size} {found_item['name']}")
                else:
                    # If only one item and no size, ask for size
                    if len(found_items) == 1:
                        return f"What size/count would you like for the {found_item['name']}? ({', '.join(available_sizes)}) 🍕", found_item, False
                    else:
                        # For multi-item, use default (first size)
                        default_size = available_sizes[0]
                        price = found_item['sizes'][default_size]
                        cart.append({
                            "name": found_item['name'],
                            "price": price,
                            "size": default_size
                        })
                        added_items.append(f"{default_size} {found_item['name']}")
            else:
                cart.append({
                    "name": found_item['name'],
                    "price": found_item['price'],
                    "size": "Regular"
                })
                added_items.append(found_item['name'])
        
        if added_items:
            items_str = ", ".join(added_items)
            return f"Added {items_str} to your cart! 🛒 Anything else?", None, False

    return None, None, False

# Main App Structure
st.set_page_config(page_title="Pizza Hut Bot", page_icon="🍕", layout="wide")

# Sidebar Navigation
mode = st.sidebar.radio("Go to", ["Chatbot", "Admin Dashboard"])

if mode == "Admin Dashboard":
    dashboard.show_dashboard()

else: # Chatbot Mode
    st.title("Pizza Hut Assistant 🍕")
    
    # Initialize Session State
    if "messages" not in st.session_state:
        st.session_state.messages = []
        st.session_state.messages.append({"role": "assistant", "content": "Hello! What do you want to:\n- **Dine in**\n- **Order** (Delivery)\n- **Take Away** (Pickup)"})

    if "workflow" not in st.session_state:
        st.session_state.workflow = None # "Dine in", "Order", "Take Away"

    if "chat_history_ids" not in st.session_state:
        st.session_state.chat_history_ids = None

    if "cart" not in st.session_state:
        st.session_state.cart = []

    if "pending_item" not in st.session_state:
        st.session_state.pending_item = None

    if "awaiting_checkout" not in st.session_state:
        st.session_state.awaiting_checkout = False # Can be False, "SELECT_SERVICE", "WAITING_ADDRESS"

    # Display chat history
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.write(message["content"])

    # User Input
    if prompt := st.chat_input("Type your message here..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.write(prompt)

        # 0. Check for Workflow selection if not set
        if st.session_state.workflow is None:
            lower_prompt = prompt.lower()
            if "dine" in lower_prompt:
                st.session_state.workflow = "Dine in"
                response_text = "Welcome to our Dine-in service! 🍽️ How many people do you need a table for?"
            elif "order" in lower_prompt or "delivery" in lower_prompt:
                st.session_state.workflow = "Order"
                response_text = "Great! We'll deliver to you. 🚗 What would you like to order? (Check our menu!)"
            elif "take" in lower_prompt or "away" in lower_prompt or "pickup" in lower_prompt:
                st.session_state.workflow = "Take Away"
                response_text = "Awesome! Extraction point set. 🛍️ What would you like to grab?"
            else:
                 response_text = "Please choose one of the options to start: **Dine in**, **Order**, or **Take Away**."
            
            st.session_state.messages.append({"role": "assistant", "content": response_text})
            with st.chat_message("assistant"):
                st.write(response_text)
            st.stop() # Stop processing to wait for next input

        # 1. Check for Policy / Service Options / Store Info / Bookings
        response_text = get_policy_response(prompt)
        
        # 2. Check for Order Intent if no policy found
        if not response_text:
            response_text, pending_update, checkout_update = process_order_intent(
                prompt, 
                st.session_state.cart, 
                st.session_state.pending_item,
                st.session_state.awaiting_checkout,
                st.session_state.workflow
            )
            
            # Handle Pending State Updates
            if pending_update == "CLEAR_PENDING":
                st.session_state.pending_item = None
            elif pending_update == "KEEP_PENDING":
                pass 
            elif isinstance(pending_update, dict):
                st.session_state.pending_item = pending_update
                
            # Handle Checkout State Updates
            if checkout_update == "CLEAR_CHECKOUT":
                st.session_state.awaiting_checkout = False
            elif checkout_update: # Logic handled states like SELECT_SERVICE
                st.session_state.awaiting_checkout = checkout_update
            elif checkout_update is False:
                pass # No change if False? Or should force clear? 
                     # Wait, process_order_intent returns False if no match.
                     # If checkout_update is None, it means no change.
                     # If checkout_update is string, it's new state.


        # 3. Fallback to DialoGPT
        if not response_text:
            new_user_input_ids = tokenizer.encode(prompt + tokenizer.eos_token, return_tensors='pt')
            
            bot_input_ids = torch.cat([st.session_state.chat_history_ids, new_user_input_ids], dim=-1) if st.session_state.chat_history_ids is not None else new_user_input_ids
            
            if bot_input_ids.shape[-1] > 1000:
                bot_input_ids = bot_input_ids[:, -1000:]

            st.session_state.chat_history_ids = model.generate(bot_input_ids, max_length=1000, pad_token_id=tokenizer.eos_token_id)
            
            response_text = tokenizer.decode(st.session_state.chat_history_ids[:, bot_input_ids.shape[-1]:][0], skip_special_tokens=True)
            
            if not response_text.strip():
                response_text = "I'm sorry, I didn't catch that. Could you please repeat? 🍕"
            else:
                 if "?" not in response_text:
                     response_text += " Would you like to see our menu?"

        st.session_state.messages.append({"role": "assistant", "content": response_text})
        with st.chat_message("assistant"):
            st.write(response_text)

    # Sidebar for Cart (Only in Chatbot Mode)
    st.sidebar.markdown("---")
    st.sidebar.header("Your Cart 🛒")
    if st.session_state.cart:
        for item in st.session_state.cart:
            st.sidebar.write(f"- {item['name']} ({item['size']}): ${item['price']}")
        st.sidebar.write("---")
        st.sidebar.markdown(f"**Total: ${sum(item['price'] for item in st.session_state.cart):.2f}**")
    else:
        st.sidebar.write("Your cart is empty.")

    st.sidebar.write("---")
    if st.sidebar.button("Save Chat History 💾"):
        import datetime
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"chat_history_{timestamp}.json"
        with open(filename, "w") as f:
            json.dump(st.session_state.messages, f, indent=4)
        st.sidebar.success(f"Chat history saved to {filename}!")
