import streamlit as st
import pandas as pd
import json
from database import get_all_orders

def show_dashboard():
    st.header("Admin Dashboard 📊")
    
    orders = get_all_orders()
    
    if not orders:
        st.info("No orders placed yet.")
        return

    # metrics
    total_revenue = sum(o.total_amount for o in orders)
    total_orders = len(orders)
    
    col1, col2 = st.columns(2)
    col1.metric("Total Revenue", f"${total_revenue:.2f}")
    col2.metric("Total Orders", total_orders)
    
    st.subheader("Recent Orders")
    
    order_data = []
    all_items = []
    
    for o in orders:
        items = json.loads(o.items_json)
        item_names = ", ".join([f"{i['name']} ({i.get('size', 'Regular')})" for i in items])
        order_data.append({
            "Order ID": o.order_id,
            "Date": o.created_at,
            "Items": item_names,
            "Total": o.total_amount,
            "Status": o.status
        })
        
        for i in items:
            all_items.append(i['name'])
            
    df_orders = pd.DataFrame(order_data)
    st.dataframe(df_orders, use_container_width=True)
    
    # Analytics - Popular Items
    st.subheader("Popular Items")
    if all_items:
        item_counts = pd.Series(all_items).value_counts()
        st.bar_chart(item_counts)
    else:
        st.write("No items data available.")

    # Analytics - Sales over time (if enough data)
    st.subheader("Sales Over Time")
    if not df_orders.empty:
        df_orders['Date'] = pd.to_datetime(df_orders['Date'])
        sales_over_time = df_orders.set_index('Date')['Total'].resample('D').sum() # Resample by Day
        st.line_chart(sales_over_time)
