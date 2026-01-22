from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime
import json
import os

Base = declarative_base()
DB_FILE = 'restaurant.db'
DATABASE_URL = f'sqlite:///{DB_FILE}'

class Menu(Base):
    __tablename__ = 'menu'
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    price = Column(Float, nullable=True) # Price can be null if it has multiple sizes, handled in logic or description
    category = Column(String, nullable=False)
    description = Column(String, nullable=True)
    sizes = Column(String, nullable=True) # JSON string for sizes

class Order(Base):
    __tablename__ = 'orders'
    id = Column(Integer, primary_key=True)
    order_id = Column(String, unique=True, nullable=False) # Helper unique ID
    items_json = Column(Text, nullable=False) # JSON list of items
    total_amount = Column(Float, nullable=False)
    status = Column(String, default="Pending")
    user_detail = Column(Text, nullable=True) # JSON or string
    created_at = Column(DateTime, default=datetime.utcnow)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)

def init_db():
    Base.metadata.create_all(engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def populate_menu_from_json(json_file_path):
    session = SessionLocal()
    # Check if menu already populated
    if session.query(Menu).count() > 0:
        session.close()
        return

    with open(json_file_path, 'r') as f:
        data = json.load(f)
    
    menu_data = data.get('menu', {})
    
    for category, items in menu_data.items():
        for item in items:
            # Handle sizes
            sizes_json = json.dumps(item.get('sizes')) if 'sizes' in item else None
            # Default price if single price exists, else None or first size
            price = None
            if not sizes_json and 'price' in item:
                 price = item['price']
            
            menu_item = Menu(
                name=item['name'],
                category=category,
                description=item.get('description', ""),
                sizes=sizes_json,
                price=price
            )
            session.add(menu_item)
    
    # Also add deals
    deals = data.get('deals', [])
    for deal in deals:
        menu_item = Menu(
             name=deal['name'],
             category='Deals',
             description=deal.get('description', ""),
             price=deal.get('price'),
             sizes=None
        )
        session.add(menu_item)

    session.commit()
    session.close()
    print("Database populated from JSON.")

def add_order(items, total, user_info=None):
    session = SessionLocal()
    import uuid
    # Use first 8 chars of UUID for a short but unique ID
    order_ref = str(uuid.uuid4())[:8].upper()
    new_order = Order(
        order_id=f"ORD-{order_ref}",
        items_json=json.dumps(items),
        total_amount=total,
        user_detail=json.dumps(user_info) if user_info else "Guest",
        status="Confirmed"
    )
    session.add(new_order)
    session.commit()
    order_id = new_order.order_id
    session.close()
    return order_id

def get_all_orders():
    session = SessionLocal()
    orders = session.query(Order).order_by(Order.created_at.desc()).all()
    session.close()
    return orders

def get_menu_items_as_dict():
    session = SessionLocal()
    items = session.query(Menu).all()
    session.close()
    
    # Reconstruct dictionary format similar to JSON for compatibility or flatter structure
    menu_dict = {}
    for item in items:
         menu_dict[item.name.lower()] = {
             "name": item.name,
             "category": item.category,
             "description": item.description,
             "price": item.price,
             "sizes": json.loads(item.sizes) if item.sizes else None
         }
    return menu_dict
