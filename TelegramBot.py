import sqlite3
import os
import io
import asyncio
from datetime import datetime, timedelta
from decimal import Decimal
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    ContextTypes,
    filters,
)
import aiohttp

# ============== CONFIGURATION ==============
# ⚠️ REPLACE WITH YOUR BOT TOKEN FROM BOTFATHER
#BOT_TOKEN = "8509066678:AAEfL_LkSF0m1LTEN8kiJv2ChPKzX1mucEg"
BOT_TOKEN = os.getenv("BOT_TOKEN")

DATABASE = "expenses.db"
CURRENCY_API = "https://api.exchangerate-api.com/v4/latest/"

# Conversation states
(MAIN_CATEGORY, SUB_CATEGORY, AMOUNT, DESCRIPTION, 
 BUDGET_CATEGORY, BUDGET_SUBCATEGORY, BUDGET_AMOUNT, 
 CURRENCY_SELECT, SET_CURRENCY) = range(9)

# ============== CATEGORIES WITH SUBCATEGORIES ==============
CATEGORIES = {
    "🍔 Food": [
        "🏢 Food at Work",
        "🍽️ Restaurant",
        "👥 Food with Friends",
        "🏠 Homemade",
        "☕ Coffee/Snacks",
        "🥡 Takeaway/Delivery",
    ],
    "🛒 Groceries": [
        "🥩 Meat",
        "🥛 Dairy Products",
        "🥬 Fruits & Vegetables",
        "🍱 Ready Meals",
        "🧴 Detergents & Cleaning",
        "🧻 Household Supplies",
        "🥫 Pantry Items",
        "🍞 Bakery",
        "🥤 Beverages",
    ],
    "🐾 Pets": [
        "🐟 Fish Food & Supplies",
        "🦜 Parrot Food & Supplies",
        "🏥 Vet & Health",
        "🧸 Pet Toys & Accessories",
        "🏠 Aquarium/Cage Maintenance",
    ],
    "🚗 Transport": [
        "⛽ Fuel",
        "🚕 Taxi/Uber",
        "🚇 Public Transport",
        "🔧 Car Maintenance",
        "🅿️ Parking",
        "🚗 Car Insurance",
    ],
    "🛍️ Shopping": [
        "👕 Clothes & Fashion",
        "👟 Shoes",
        "📱 Electronics",
        "🧴 Personal Care",
        "💄 Beauty & Cosmetics",
        "🛋️ Furniture",
        "🛍️ Other Shopping",
    ],
    "🎮 Entertainment": [
        "☕ Coffee Shop",
        "🎬 Movies/Cinema",
        "🎮 Games & Gaming",
        "🎵 Music/Concerts",
        "📚 Books & Magazines",
        "🎉 Events/Parties",
        "🍻 Bars & Nightlife",
        "🎨 Hobbies",
        "📺 Streaming Services",
    ],
    "💊 Health": [
        "💊 Medicine & Pharmacy",
        "🏥 Doctor/Hospital",
        "🦷 Dentist",
        "👓 Optical/Eye Care",
        "🏋️ Gym & Fitness",
        "💆 Wellness & Spa",
        "🧠 Mental Health",
    ],
    "📱 Bills & Utilities": [
        "📱 Phone & Mobile",
        "🌐 Internet",
        "💡 Electricity",
        "💧 Water",
        "🔥 Gas/Heating",
        "📺 TV & Subscriptions",
        "🏦 Bank Loan Payment",
        "💳 Credit Card Payment",
        "🏠 Insurance",
    ],
    "🏠 Rent & Housing": [
        "🏠 Monthly Rent",
        "🔧 Home Maintenance",
        "🧹 Cleaning Services",
        "🪑 Home Improvement",
        "🔒 Security",
    ],
    "💼 Work": [
        "💻 Equipment",
        "📎 Office Supplies",
        "👔 Work Clothes",
        "📖 Training & Courses",
        "🍽️ Business Meals",
    ],
    "📚 Education": [
        "📚 Courses & Classes",
        "📖 Books & Materials",
        "🎓 Tuition Fees",
        "✏️ School Supplies",
        "💻 Online Learning",
    ],
    "🎁 Gifts & Donations": [
        "🎂 Birthday Gifts",
        "💒 Wedding Gifts",
        "🎄 Holiday Gifts",
        "💝 Special Occasions",
        "🤝 Charity & Donations",
    ],
    "✈️ Travel": [
        "✈️ Flights",
        "🏨 Hotels & Accommodation",
        "🚗 Travel Transport",
        "🎫 Tours & Activities",
        "🍴 Travel Food",
        "🧳 Travel Gear",
    ],
    "💰 Savings & Investments": [
        "💰 Savings Account",
        "📈 Investments",
        "🏦 Emergency Fund",
        "🎯 Goal Savings",
    ],
    "✨ Other": [
        "💵 Cash Withdrawal",
        "🔄 Transfer",
        "🎲 Miscellaneous",
    ],
}

# Flatten for quick lookup
ALL_SUBCATEGORIES = {}
for main_cat, sub_cats in CATEGORIES.items():
    for sub_cat in sub_cats:
        ALL_SUBCATEGORIES[sub_cat] = main_cat

# Quick keywords for fast entry
QUICK_KEYWORDS = {
    "meat": "🥩 Meat", "chicken": "🥩 Meat", "beef": "🥩 Meat",
    "dairy": "🥛 Dairy Products", "milk": "🥛 Dairy Products", 
    "cheese": "🥛 Dairy Products", "yogurt": "🥛 Dairy Products", "eggs": "🥛 Dairy Products",
    "fruits": "🥬 Fruits & Vegetables", "vegetables": "🥬 Fruits & Vegetables",
    "veggies": "🥬 Fruits & Vegetables", "produce": "🥬 Fruits & Vegetables",
    "ready": "🍱 Ready Meals", "readymeal": "🍱 Ready Meals", "frozen": "🍱 Ready Meals",
    "detergent": "🧴 Detergents & Cleaning", "cleaning": "🧴 Detergents & Cleaning",
    "soap": "🧴 Detergents & Cleaning", "laundry": "🧴 Detergents & Cleaning",
    "restaurant": "🍽️ Restaurant", "dinner": "🍽️ Restaurant",
    "lunch": "🏢 Food at Work", "work": "🏢 Food at Work", "worklunch": "🏢 Food at Work",
    "friends": "👥 Food with Friends",
    "takeaway": "🥡 Takeaway/Delivery", "delivery": "🥡 Takeaway/Delivery",
    "fishfood": "🐟 Fish Food & Supplies", "aquarium": "🐟 Fish Food & Supplies",
    "parrot": "🦜 Parrot Food & Supplies", "birdfood": "🦜 Parrot Food & Supplies", "bird": "🦜 Parrot Food & Supplies",
    "vet": "🏥 Vet & Health", "petvet": "🏥 Vet & Health",
    "coffee": "☕ Coffee Shop", "cafe": "☕ Coffee Shop", "coffeeshop": "☕ Coffee Shop", "starbucks": "☕ Coffee Shop",
    "movie": "🎬 Movies/Cinema", "cinema": "🎬 Movies/Cinema",
    "games": "🎮 Games & Gaming", "gaming": "🎮 Games & Gaming",
    "bar": "🍻 Bars & Nightlife", "drinks": "🍻 Bars & Nightlife",
    "party": "🎉 Events/Parties",
    "uber": "🚕 Taxi/Uber", "taxi": "🚕 Taxi/Uber",
    "fuel": "⛽ Fuel", "gas": "⛽ Fuel", "petrol": "⛽ Fuel",
    "parking": "🅿️ Parking",
    "bus": "🚇 Public Transport", "metro": "🚇 Public Transport", "train": "🚇 Public Transport",
    "phone": "📱 Phone & Mobile", "mobile": "📱 Phone & Mobile",
    "internet": "🌐 Internet", "wifi": "🌐 Internet",
    "electricity": "💡 Electricity", "electric": "💡 Electricity",
    "water": "💧 Water",
    "loan": "🏦 Bank Loan Payment", "bankloan": "🏦 Bank Loan Payment", "mortgage": "🏦 Bank Loan Payment",
    "creditcard": "💳 Credit Card Payment",
    "clothes": "👕 Clothes & Fashion", "clothing": "👕 Clothes & Fashion",
    "shoes": "👟 Shoes",
    "electronics": "📱 Electronics", "tech": "📱 Electronics",
    "medicine": "💊 Medicine & Pharmacy", "pharmacy": "💊 Medicine & Pharmacy",
    "doctor": "🏥 Doctor/Hospital", "hospital": "🏥 Doctor/Hospital",
    "dentist": "🦷 Dentist",
    "gym": "🏋️ Gym & Fitness",
    "rent": "🏠 Monthly Rent",
    "cash": "💵 Cash Withdrawal", "atm": "💵 Cash Withdrawal",
}

# Supported currencies
CURRENCIES = {
    "USD": "$", "EUR": "€", "GBP": "£", "JPY": "¥", "CAD": "C$",
    "AUD": "A$", "INR": "₹", "BRL": "R$", "MXN": "MX$", "KRW": "₩",
    "TRY": "₺", "RUB": "₽", "SAR": "﷼", "AED": "د.إ", "EGP": "E£",
    "CNY": "¥", "CHF": "Fr", "SEK": "kr", "NOK": "kr", "DKK": "kr",
}

# ============== DATABASE SETUP ==============
def init_db():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            main_category TEXT,
            sub_category TEXT,
            amount REAL,
            original_amount REAL,
            original_currency TEXT,
            description TEXT,
            date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_settings (
            user_id INTEGER PRIMARY KEY,
            currency TEXT DEFAULT 'USD',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            category TEXT,
            category_type TEXT DEFAULT 'sub',
            monthly_limit REAL,
            UNIQUE(user_id, category)
        )
    """)
    
    conn.commit()
    conn.close()

# ============== DATABASE CLASS ==============
class Database:
    @staticmethod
    def get_connection():
        return sqlite3.connect(DATABASE)
    
    @staticmethod
    def get_user_currency(user_id):
        conn = Database.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT currency FROM user_settings WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        conn.close()
        return result[0] if result else "USD"
    
    @staticmethod
    def set_user_currency(user_id, currency):
        conn = Database.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO user_settings (user_id, currency) VALUES (?, ?)
            ON CONFLICT(user_id) DO UPDATE SET currency = ?
        """, (user_id, currency, currency))
        conn.commit()
        conn.close()
    
    @staticmethod
    def add_expense(user_id, main_category, sub_category, amount, original_amount, original_currency, description):
        conn = Database.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO expenses (user_id, main_category, sub_category, amount, original_amount, original_currency, description)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (user_id, main_category, sub_category, amount, original_amount, original_currency, description))
        expense_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return expense_id
    
    @staticmethod
    def get_expenses(user_id, days=None):
        conn = Database.get_connection()
        cursor = conn.cursor()
        
        if days:
            date_limit = datetime.now() - timedelta(days=days)
            cursor.execute("""
                SELECT * FROM expenses WHERE user_id = ? AND date >= ? ORDER BY date DESC
            """, (user_id, date_limit))
        else:
            cursor.execute("SELECT * FROM expenses WHERE user_id = ? ORDER BY date DESC", (user_id,))
        
        expenses = cursor.fetchall()
        conn.close()
        return expenses
    
    @staticmethod
    def get_spending_by_main_category(user_id, days=None, month=None, year=None):
        conn = Database.get_connection()
        cursor = conn.cursor()
        
        if month and year:
            cursor.execute("""
                SELECT main_category, SUM(amount), COUNT(*) FROM expenses 
                WHERE user_id = ? AND strftime('%m', date) = ? AND strftime('%Y', date) = ?
                GROUP BY main_category ORDER BY SUM(amount) DESC
            """, (user_id, f"{month:02d}", str(year)))
        elif days:
            date_limit = datetime.now() - timedelta(days=days)
            cursor.execute("""
                SELECT main_category, SUM(amount), COUNT(*) FROM expenses 
                WHERE user_id = ? AND date >= ? GROUP BY main_category ORDER BY SUM(amount) DESC
            """, (user_id, date_limit))
        else:
            cursor.execute("""
                SELECT main_category, SUM(amount), COUNT(*) FROM expenses 
                WHERE user_id = ? GROUP BY main_category ORDER BY SUM(amount) DESC
            """, (user_id,))
        
        result = cursor.fetchall()
        conn.close()
        return result
    
    @staticmethod
    def get_spending_by_sub_category(user_id, main_category=None, days=None):
        conn = Database.get_connection()
        cursor = conn.cursor()
        
        if main_category and days:
            date_limit = datetime.now() - timedelta(days=days)
            cursor.execute("""
                SELECT sub_category, SUM(amount), COUNT(*) FROM expenses 
                WHERE user_id = ? AND main_category = ? AND date >= ?
                GROUP BY sub_category ORDER BY SUM(amount) DESC
            """, (user_id, main_category, date_limit))
        elif main_category:
            cursor.execute("""
                SELECT sub_category, SUM(amount), COUNT(*) FROM expenses 
                WHERE user_id = ? AND main_category = ?
                GROUP BY sub_category ORDER BY SUM(amount) DESC
            """, (user_id, main_category))
        elif days:
            date_limit = datetime.now() - timedelta(days=days)
            cursor.execute("""
                SELECT sub_category, SUM(amount), COUNT(*) FROM expenses 
                WHERE user_id = ? AND date >= ? GROUP BY sub_category ORDER BY SUM(amount) DESC
            """, (user_id, date_limit))
        else:
            cursor.execute("""
                SELECT sub_category, SUM(amount), COUNT(*) FROM expenses 
                WHERE user_id = ? GROUP BY sub_category ORDER BY SUM(amount) DESC
            """, (user_id,))
        
        result = cursor.fetchall()
        conn.close()
        return result
    
    @staticmethod
    def get_spending_detailed(user_id, days=None):
        conn = Database.get_connection()
        cursor = conn.cursor()
        
        if days:
            date_limit = datetime.now() - timedelta(days=days)
            cursor.execute("""
                SELECT main_category, sub_category, SUM(amount), COUNT(*) FROM expenses 
                WHERE user_id = ? AND date >= ?
                GROUP BY main_category, sub_category ORDER BY main_category, SUM(amount) DESC
            """, (user_id, date_limit))
        else:
            cursor.execute("""
                SELECT main_category, sub_category, SUM(amount), COUNT(*) FROM expenses 
                WHERE user_id = ? GROUP BY main_category, sub_category ORDER BY main_category, SUM(amount) DESC
            """, (user_id,))
        
        result = cursor.fetchall()
        conn.close()
        return result
    
    @staticmethod
    def get_daily_spending(user_id, days=30):
        conn = Database.get_connection()
        cursor = conn.cursor()
        date_limit = datetime.now() - timedelta(days=days)
        cursor.execute("""
            SELECT date(date), SUM(amount) FROM expenses 
            WHERE user_id = ? AND date >= ? GROUP BY date(date) ORDER BY date(date)
        """, (user_id, date_limit))
        result = cursor.fetchall()
        conn.close()
        return result
    
    @staticmethod
    def delete_expense(expense_id, user_id):
        conn = Database.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM expenses WHERE id = ? AND user_id = ?", (expense_id, user_id))
        deleted = cursor.rowcount > 0
        conn.commit()
        conn.close()
        return deleted
    
    @staticmethod
    def clear_all_expenses(user_id):
        conn = Database.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM expenses WHERE user_id = ?", (user_id,))
        cursor.execute("DELETE FROM budgets WHERE user_id = ?", (user_id,))
        conn.commit()
        conn.close()
    
    @staticmethod
    def set_budget(user_id, category, limit, category_type="sub"):
        conn = Database.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO budgets (user_id, category, category_type, monthly_limit) VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, category) DO UPDATE SET monthly_limit = ?, category_type = ?
        """, (user_id, category, category_type, limit, limit, category_type))
        conn.commit()
        conn.close()
    
    @staticmethod
    def get_budgets(user_id):
        conn = Database.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT category, monthly_limit, category_type FROM budgets WHERE user_id = ?", (user_id,))
        result = cursor.fetchall()
        conn.close()
        return {cat: {"limit": limit, "type": cat_type} for cat, limit, cat_type in result}
    
    @staticmethod
    def get_budget(user_id, category):
        conn = Database.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT monthly_limit FROM budgets WHERE user_id = ? AND category = ?", (user_id, category))
        result = cursor.fetchone()
        conn.close()
        return result[0] if result else None
    
    @staticmethod
    def delete_budget(user_id, category):
        conn = Database.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM budgets WHERE user_id = ? AND category = ?", (user_id, category))
        deleted = cursor.rowcount > 0
        conn.commit()
        conn.close()
        return deleted
    
    @staticmethod
    def get_current_month_category_spending(user_id, sub_category=None, main_category=None):
        conn = Database.get_connection()
        cursor = conn.cursor()
        now = datetime.now()
        
        if sub_category:
            cursor.execute("""
                SELECT SUM(amount) FROM expenses 
                WHERE user_id = ? AND sub_category = ?
                AND strftime('%m', date) = ? AND strftime('%Y', date) = ?
            """, (user_id, sub_category, f"{now.month:02d}", str(now.year)))
        elif main_category:
            cursor.execute("""
                SELECT SUM(amount) FROM expenses 
                WHERE user_id = ? AND main_category = ?
                AND strftime('%m', date) = ? AND strftime('%Y', date) = ?
            """, (user_id, main_category, f"{now.month:02d}", str(now.year)))
        else:
            return 0
        
        result = cursor.fetchone()
        conn.close()
        return result[0] if result[0] else 0

# ============== CURRENCY CONVERTER ==============
class CurrencyConverter:
    _rates = {}
    _last_update = None
    
    @classmethod
    async def get_rates(cls, base="USD"):
        if cls._rates and cls._last_update and (datetime.now() - cls._last_update).seconds < 3600:
            return cls._rates
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{CURRENCY_API}{base}") as response:
                    if response.status == 200:
                        data = await response.json()
                        cls._rates = data.get("rates", {})
                        cls._last_update = datetime.now()
                        return cls._rates
        except Exception as e:
            print(f"Currency API error: {e}")
        return cls._rates or {"USD": 1}
    
    @classmethod
    async def convert(cls, amount, from_currency, to_currency):
        if from_currency == to_currency:
            return amount
        rates = await cls.get_rates("USD")
        if from_currency != "USD":
            amount_usd = amount / rates.get(from_currency, 1)
        else:
            amount_usd = amount
        if to_currency != "USD":
            return amount_usd * rates.get(to_currency, 1)
        return amount_usd

# ============== CHART GENERATOR ==============
class ChartGenerator:
    @staticmethod
    def create_pie_chart(data, title, currency_symbol="$"):
        if not data:
            return None
        plt.figure(figsize=(10, 8))
        plt.style.use('seaborn-v0_8-pastel')
        categories = [item[0] for item in data]
        amounts = [item[1] for item in data]
        colors = plt.cm.Set3(range(len(categories)))
        
        def autopct_format(pct, allvals):
            absolute = int(round(pct/100.*sum(allvals)))
            return f'{pct:.1f}%\n({currency_symbol}{absolute:,})'
        
        wedges, texts, autotexts = plt.pie(
            amounts, labels=categories, autopct=lambda pct: autopct_format(pct, amounts),
            colors=colors, explode=[0.02] * len(categories), shadow=True, startangle=90
        )
        plt.setp(autotexts, size=9, weight="bold")
        plt.setp(texts, size=10)
        plt.title(title, fontsize=14, fontweight='bold', pad=20)
        total = sum(amounts)
        plt.figtext(0.5, 0.02, f'Total: {currency_symbol}{total:,.2f}', ha='center', fontsize=12, fontweight='bold')
        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=150, bbox_inches='tight', facecolor='white', edgecolor='none')
        buf.seek(0)
        plt.close()
        return buf
    
    @staticmethod
    def create_bar_chart(data, title, currency_symbol="$"):
        if not data:
            return None
        plt.figure(figsize=(12, max(6, len(data) * 0.5)))
        plt.style.use('seaborn-v0_8-whitegrid')
        categories = [item[0] for item in data][::-1]
        amounts = [item[1] for item in data][::-1]
        colors = plt.cm.viridis([i/len(categories) for i in range(len(categories))])
        bars = plt.barh(categories, amounts, color=colors, edgecolor='white', height=0.6)
        for bar, amount in zip(bars, amounts):
            plt.text(bar.get_width() + max(amounts)*0.01, bar.get_y() + bar.get_height()/2,
                    f'{currency_symbol}{amount:,.2f}', va='center', fontsize=10)
        plt.xlabel('Amount', fontsize=11)
        plt.title(title, fontsize=14, fontweight='bold', pad=20)
        plt.xlim(0, max(amounts) * 1.2)
        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=150, bbox_inches='tight', facecolor='white', edgecolor='none')
        buf.seek(0)
        plt.close()
        return buf
    
    @staticmethod
    def create_line_chart(data, title, currency_symbol="$"):
        if not data:
            return None
        plt.figure(figsize=(14, 6))
        plt.style.use('seaborn-v0_8-whitegrid')
        dates = [item[0] for item in data]
        amounts = [item[1] for item in data]
        plt.fill_between(range(len(dates)), amounts, alpha=0.3, color='#2196F3')
        plt.plot(range(len(dates)), amounts, marker='o', linewidth=2, markersize=6, color='#1976D2')
        if len(dates) > 15:
            step = len(dates) // 10
            plt.xticks(range(0, len(dates), step), [dates[i] for i in range(0, len(dates), step)], rotation=45, ha='right')
        else:
            plt.xticks(range(len(dates)), dates, rotation=45, ha='right')
        plt.ylabel(f'Amount ({currency_symbol})', fontsize=11)
        plt.xlabel('Date', fontsize=11)
        plt.title(title, fontsize=14, fontweight='bold', pad=20)
        avg = sum(amounts) / len(amounts)
        plt.axhline(y=avg, color='red', linestyle='--', alpha=0.7, label=f'Average: {currency_symbol}{avg:,.2f}')
        plt.legend()
        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=150, bbox_inches='tight', facecolor='white', edgecolor='none')
        buf.seek(0)
        plt.close()
        return buf
    
    @staticmethod
    def create_budget_chart(budgets, spending, currency_symbol="$"):
        if not budgets:
            return None
        plt.figure(figsize=(12, max(6, len(budgets) * 0.6)))
        plt.style.use('seaborn-v0_8-whitegrid')
        categories = list(budgets.keys())
        budget_amounts = [budgets[cat]["limit"] for cat in categories]
        spent_amounts = [spending.get(cat, 0) for cat in categories]
        y_pos = range(len(categories))
        height = 0.35
        plt.barh([y - height/2 for y in y_pos], budget_amounts, height, label='Budget', color='#4CAF50', alpha=0.8)
        plt.barh([y + height/2 for y in y_pos], spent_amounts, height, label='Spent', color='#F44336', alpha=0.8)
        plt.yticks(y_pos, categories)
        plt.xlabel(f'Amount ({currency_symbol})')
        plt.title('Budget vs Actual Spending', fontsize=14, fontweight='bold')
        plt.legend(loc='lower right')
        for i, (budget, spent) in enumerate(zip(budget_amounts, spent_amounts)):
            pct = (spent / budget * 100) if budget > 0 else 0
            color = 'red' if pct > 100 else 'green'
            plt.text(max(budget, spent) + max(budget_amounts)*0.02, i, f'{pct:.0f}%', va='center', color=color, fontweight='bold')
        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=150, bbox_inches='tight', facecolor='white', edgecolor='none')
        buf.seek(0)
        plt.close()
        return buf

# ============== EXPORTER ==============
class Exporter:
    @staticmethod
    def to_csv(expenses, currency):
        if not expenses:
            return None
        df = pd.DataFrame(expenses, columns=['ID', 'User ID', 'Main Category', 'Sub Category', 'Amount', 'Original Amount', 'Original Currency', 'Description', 'Date'])
        df = df.drop('User ID', axis=1)
        df['Date'] = pd.to_datetime(df['Date']).dt.strftime('%Y-%m-%d %H:%M')
        buf = io.StringIO()
        df.to_csv(buf, index=False)
        buf.seek(0)
        return io.BytesIO(buf.getvalue().encode())
    
    @staticmethod
    def to_excel(expenses, spending_by_category, currency, currency_symbol):
        if not expenses:
            return None
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine='openpyxl') as writer:
            df_expenses = pd.DataFrame(expenses, columns=['ID', 'User ID', 'Main Category', 'Sub Category', 'Amount', 'Original Amount', 'Original Currency', 'Description', 'Date'])
            df_expenses = df_expenses.drop('User ID', axis=1)
            df_expenses['Date'] = pd.to_datetime(df_expenses['Date']).dt.strftime('%Y-%m-%d %H:%M')
            df_expenses.to_excel(writer, sheet_name='All Transactions', index=False)
            if spending_by_category:
                df_summary = pd.DataFrame(spending_by_category, columns=['Category', 'Total', 'Count'])
                df_summary['Average'] = df_summary['Total'] / df_summary['Count']
                df_summary['Percentage'] = (df_summary['Total'] / df_summary['Total'].sum() * 100).round(1)
                df_summary.to_excel(writer, sheet_name='Summary by Category', index=False)
            df_expenses['Month'] = pd.to_datetime(df_expenses['Date']).dt.to_period('M')
            monthly = df_expenses.groupby('Month')['Amount'].agg(['sum', 'count', 'mean']).reset_index()
            monthly.columns = ['Month', 'Total', 'Transactions', 'Average']
            monthly['Month'] = monthly['Month'].astype(str)
            monthly.to_excel(writer, sheet_name='Monthly Summary', index=False)
            df_expenses['Day'] = pd.to_datetime(df_expenses['Date']).dt.date
            daily = df_expenses.groupby('Day')['Amount'].sum().reset_index()
            daily.columns = ['Date', 'Total']
            daily.to_excel(writer, sheet_name='Daily Summary', index=False)
        buf.seek(0)
        return buf

# ============== BOT HANDLERS ==============
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_currency = Database.get_user_currency(update.effective_user.id)
    currency_symbol = CURRENCIES.get(user_currency, "$")
    await update.message.reply_text(
        f"💰 *Welcome to Expense Tracker Pro!*\n\n"
        f"Your currency: {user_currency} ({currency_symbol})\n\n"
        f"*📝 Basic Commands:*\n"
        f"/add - Add new expense\n"
        f"/quick - Quick add format help\n"
        f"/categories - View all categories\n\n"
        f"*📊 View Spending:*\n"
        f"/today - Today's spending\n"
        f"/week - This week's spending\n"
        f"/month - This month's spending\n"
        f"/year - This year's spending\n"
        f"/all - All time spending\n"
        f"/detailed - Detailed breakdown\n"
        f"/history - Recent transactions\n\n"
        f"*📈 Charts & Reports:*\n"
        f"/chart - Pie chart\n"
        f"/barchart - Bar chart\n"
        f"/trend - Spending trend\n"
        f"/report - Monthly report\n\n"
        f"*💵 Budget:*\n"
        f"/setbudget - Set category budget\n"
        f"/budgets - View all budgets\n"
        f"/deletebudget - Remove budget\n\n"
        f"*🌍 Currency:*\n"
        f"/currency - Change currency\n"
        f"/convert - Convert currencies\n\n"
        f"*📤 Export:*\n"
        f"/export - Export to CSV\n"
        f"/exportexcel - Export to Excel\n\n"
        f"*🔧 Other:*\n"
        f"/delete <id> - Delete expense\n"
        f"/clear - Clear all data",
        parse_mode="Markdown"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await start(update, context)

# ============== ADD EXPENSE ==============
async def add_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = []
    row = []
    for main_cat in CATEGORIES.keys():
        row.append(InlineKeyboardButton(main_cat, callback_data=f"maincat_{main_cat}"))
        if len(row) == 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    await update.message.reply_text("📂 *Select a category:*", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    return MAIN_CATEGORY

async def main_category_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    main_category = query.data.replace("maincat_", "")
    context.user_data["main_category"] = main_category
    subcategories = CATEGORIES.get(main_category, [])
    keyboard = []
    row = []
    for sub_cat in subcategories:
        row.append(InlineKeyboardButton(sub_cat, callback_data=f"subcat_{sub_cat}"))
        if len(row) == 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    keyboard.append([InlineKeyboardButton("⬅️ Back", callback_data="back_to_main")])
    await query.edit_message_text(f"*{main_category}*\n\nSelect specific type:", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    return SUB_CATEGORY

async def back_to_main_categories(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    keyboard = []
    row = []
    for main_cat in CATEGORIES.keys():
        row.append(InlineKeyboardButton(main_cat, callback_data=f"maincat_{main_cat}"))
        if len(row) == 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    await query.edit_message_text("📂 *Select a category:*", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    return MAIN_CATEGORY

async def sub_category_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    sub_category = query.data.replace("subcat_", "")
    context.user_data["sub_category"] = sub_category
    user_id = update.effective_user.id
    user_currency = Database.get_user_currency(user_id)
    currency_symbol = CURRENCIES.get(user_currency, "$")
    main_cat = context.user_data["main_category"]
    await query.edit_message_text(
        f"*{main_cat}* → *{sub_category}*\n\n💵 Enter the amount ({currency_symbol}):\n\n_You can also specify currency: 50 EUR_",
        parse_mode="Markdown"
    )
    return AMOUNT

async def amount_entered(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip().upper()
    user_id = update.effective_user.id
    user_currency = Database.get_user_currency(user_id)
    parts = text.split()
    try:
        amount = float(parts[0].replace(",", "."))
        if amount <= 0:
            raise ValueError
        if len(parts) > 1 and parts[1] in CURRENCIES:
            original_currency = parts[1]
        else:
            original_currency = user_currency
        context.user_data["original_amount"] = amount
        context.user_data["original_currency"] = original_currency
        converted = await CurrencyConverter.convert(amount, original_currency, user_currency)
        context.user_data["amount"] = converted
        if original_currency != user_currency:
            await update.message.reply_text(f"💱 {amount:.2f} {original_currency} = {converted:.2f} {user_currency}\n\n📝 Enter description (or /skip):")
        else:
            await update.message.reply_text("📝 Enter description (or /skip):")
        return DESCRIPTION
    except (ValueError, IndexError):
        await update.message.reply_text("❌ Please enter a valid positive number:")
        return AMOUNT

async def description_entered(update: Update, context: ContextTypes.DEFAULT_TYPE):
    return await save_expense(update, context, update.message.text)

async def skip_description(update: Update, context: ContextTypes.DEFAULT_TYPE):
    return await save_expense(update, context, "")

async def save_expense(update: Update, context: ContextTypes.DEFAULT_TYPE, description: str):
    user_id = update.effective_user.id
    main_category = context.user_data["main_category"]
    sub_category = context.user_data["sub_category"]
    amount = context.user_data["amount"]
    original_amount = context.user_data["original_amount"]
    original_currency = context.user_data["original_currency"]
    user_currency = Database.get_user_currency(user_id)
    currency_symbol = CURRENCIES.get(user_currency, "$")
    
    expense_id = Database.add_expense(user_id, main_category, sub_category, amount, original_amount, original_currency, description)
    
    desc_text = f"\nDescription: {description}" if description else ""
    message = f"✅ *Expense #{expense_id} added!*\n\nCategory: {main_category}\nType: {sub_category}\nAmount: {currency_symbol}{amount:.2f}{desc_text}"
    
    budget_limit = Database.get_budget(user_id, sub_category) or Database.get_budget(user_id, main_category)
    if budget_limit:
        spent = Database.get_current_month_category_spending(user_id, sub_category, main_category)
        remaining = budget_limit - spent
        percentage = (spent / budget_limit) * 100
        if percentage >= 100:
            message += f"\n\n🚨 *BUDGET EXCEEDED!*\nSpent: {currency_symbol}{spent:.2f} / {currency_symbol}{budget_limit:.2f}"
        elif percentage >= 80:
            message += f"\n\n⚠️ *Budget Warning: {percentage:.0f}% used*\nRemaining: {currency_symbol}{remaining:.2f}"
    
    await update.message.reply_text(message, parse_mode="Markdown")
    context.user_data.clear()
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("❌ Cancelled.")
    return ConversationHandler.END

# ============== QUICK ADD ==============
async def quick_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "⚡ *Quick Add Format:*\n\n"
        "`<amount> <keyword> [description]`\n\n"
        "*Examples:*\n"
        "• `50 restaurant dinner`\n"
        "• `25 uber to airport`\n"
        "• `15 coffee latte`\n"
        "• `100 meat chicken`\n"
        "• `30 veggies weekly`\n"
        "• `500 loan monthly`\n"
        "• `8 fishfood pellets`\n"
        "• `12 parrot seeds`\n"
        "• `50 EUR restaurant`\n\n"
        "Use /categories for all options.",
        parse_mode="Markdown"
    )

async def show_categories(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = "📂 *All Categories*\n\n"
    for main_cat, subs in CATEGORIES.items():
        message += f"*{main_cat}*\n"
        for sub in subs:
            message += f"  • {sub}\n"
        message += "\n"
    await update.message.reply_text(message, parse_mode="Markdown")

async def quick_add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    parts = text.split(maxsplit=3)
    
    if len(parts) >= 2:
        try:
            amount = float(parts[0].replace(",", "."))
            if amount <= 0:
                raise ValueError
            
            user_id = update.effective_user.id
            user_currency = Database.get_user_currency(user_id)
            currency_symbol = CURRENCIES.get(user_currency, "$")
            
            idx = 1
            original_currency = user_currency
            if parts[1].upper() in CURRENCIES:
                original_currency = parts[1].upper()
                idx = 2
            
            if idx >= len(parts):
                raise ValueError
            
            category_input = parts[idx].lower().replace(" ", "")
            description = parts[idx + 1] if len(parts) > idx + 1 else ""
            
            matched_sub = None
            matched_main = None
            
            if category_input in QUICK_KEYWORDS:
                matched_sub = QUICK_KEYWORDS[category_input]
                matched_main = ALL_SUBCATEGORIES[matched_sub]
            
            if not matched_sub:
                for main_cat, sub_cats in CATEGORIES.items():
                    for sub_cat in sub_cats:
                        sub_name = sub_cat.split(" ", 1)[1].lower().replace(" ", "").replace("&", "")
                        if category_input in sub_name or sub_name.startswith(category_input):
                            matched_sub = sub_cat
                            matched_main = main_cat
                            break
                    if matched_sub:
                        break
            
            if not matched_sub:
                for main_cat in CATEGORIES.keys():
                    main_name = main_cat.split(" ", 1)[1].lower().replace(" ", "")
                    if category_input in main_name:
                        matched_main = main_cat
                        matched_sub = CATEGORIES[main_cat][0]
                        break
            
            if not matched_sub:
                await update.message.reply_text(f"❌ Unknown: *{category_input}*\n\nUse /categories to see options.", parse_mode="Markdown")
                return
            
            converted_amount = await CurrencyConverter.convert(amount, original_currency, user_currency)
            expense_id = Database.add_expense(user_id, matched_main, matched_sub, converted_amount, amount, original_currency, description)
            
            message = f"✅ #{expense_id}: {matched_sub}\n💵 {currency_symbol}{converted_amount:.2f}"
            if original_currency != user_currency:
                message += f" (from {amount:.2f} {original_currency})"
            if description:
                message += f"\n📝 {description}"
            
            budget_limit = Database.get_budget(user_id, matched_sub) or Database.get_budget(user_id, matched_main)
            if budget_limit:
                spent = Database.get_current_month_category_spending(user_id, matched_sub, matched_main)
                percentage = (spent / budget_limit) * 100
                if percentage >= 100:
                    message += f"\n\n🚨 *BUDGET EXCEEDED!*"
                elif percentage >= 80:
                    message += f"\n\n⚠️ Budget: {percentage:.0f}% used"
            
            await update.message.reply_text(message, parse_mode="Markdown")
            return
        except (ValueError, IndexError):
            pass
    
    await quick_help(update, context)

# ============== VIEW SPENDING ==============
async def view_today(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await view_spending(update, context, days=1, period="Today")

async def view_week(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await view_spending(update, context, days=7, period="This Week")

async def view_month(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await view_spending(update, context, days=30, period="This Month")

async def view_year(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await view_spending(update, context, days=365, period="This Year")

async def view_all(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await view_spending(update, context, days=None, period="All Time")

async def view_spending(update: Update, context: ContextTypes.DEFAULT_TYPE, days, period):
    user_id = update.effective_user.id
    user_currency = Database.get_user_currency(user_id)
    currency_symbol = CURRENCIES.get(user_currency, "$")
    main_spending = Database.get_spending_by_main_category(user_id, days)
    
    if not main_spending:
        await update.message.reply_text(f"📊 *{period} Spending*\n\nNo expenses recorded.", parse_mode="Markdown")
        return
    
    total = sum(amount for _, amount, _ in main_spending)
    total_transactions = sum(count for _, _, count in main_spending)
    
    message = f"📊 *{period} Spending*\n\n"
    for main_cat, amount, count in main_spending:
        percentage = (amount / total) * 100
        bar_length = int(percentage / 5)
        bar = "█" * bar_length + "░" * (20 - bar_length)
        message += f"*{main_cat}*\n{bar}\n{currency_symbol}{amount:,.2f} ({percentage:.1f}%) • {count} txn\n\n"
    
    message += f"━━━━━━━━━━━━━━━\n💰 *Total: {currency_symbol}{total:,.2f}*\n📝 Transactions: {total_transactions}"
    if days:
        message += f"\n📅 Avg/day: {currency_symbol}{total/days:,.2f}"
    
    keyboard = [[InlineKeyboardButton(f"📂 {main_cat} details", callback_data=f"details_{main_cat}_{days if days else 0}")] for main_cat, _, _ in main_spending]
    
    await update.message.reply_text(message, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(keyboard) if keyboard else None)

async def view_category_details(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    parts = query.data.replace("details_", "").rsplit("_", 1)
    main_category = parts[0]
    days = int(parts[1]) if parts[1] != "0" else None
    
    user_id = update.effective_user.id
    user_currency = Database.get_user_currency(user_id)
    currency_symbol = CURRENCIES.get(user_currency, "$")
    sub_spending = Database.get_spending_by_sub_category(user_id, main_category, days)
    
    if not sub_spending:
        await query.message.reply_text(f"No details for {main_category}")
        return
    
    total = sum(amount for _, amount, _ in sub_spending)
    period = f"Last {days} days" if days else "All time"
    message = f"📂 *{main_category}* - Details\n_{period}_\n\n"
    
    for sub_cat, amount, count in sub_spending:
        percentage = (amount / total) * 100
        message += f"  {sub_cat}\n    {currency_symbol}{amount:,.2f} ({percentage:.1f}%) • {count} txn\n\n"
    
    message += f"━━━━━━━━━━━━━━━\n💰 *Category Total: {currency_symbol}{total:,.2f}*"
    await query.message.reply_text(message, parse_mode="Markdown")

async def view_detailed(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_currency = Database.get_user_currency(user_id)
    currency_symbol = CURRENCIES.get(user_currency, "$")
    days = 30
    if context.args:
        try:
            days = int(context.args[0])
        except ValueError:
            pass
    
    detailed = Database.get_spending_detailed(user_id, days)
    if not detailed:
        await update.message.reply_text("📊 No expenses recorded.")
        return
    
    grouped = {}
    for main_cat, sub_cat, amount, count in detailed:
        if main_cat not in grouped:
            grouped[main_cat] = {"total": 0, "subs": []}
        grouped[main_cat]["total"] += amount
        grouped[main_cat]["subs"].append((sub_cat, amount, count))
    
    grand_total = sum(g["total"] for g in grouped.values())
    message = f"📊 *Detailed Spending (Last {days} days)*\n\n"
    
    for main_cat, data in sorted(grouped.items(), key=lambda x: x[1]["total"], reverse=True):
        main_pct = (data["total"] / grand_total) * 100
        message += f"*{main_cat}* - {currency_symbol}{data['total']:,.2f} ({main_pct:.1f}%)\n"
        for sub_cat, amount, count in data["subs"]:
            sub_pct = (amount / data["total"]) * 100
            message += f"  ├─ {sub_cat}\n  │   {currency_symbol}{amount:,.2f} ({sub_pct:.0f}%) • {count} txn\n"
        message += "\n"
    
    message += f"━━━━━━━━━━━━━━━\n💰 *Grand Total: {currency_symbol}{grand_total:,.2f}*"
    await update.message.reply_text(message, parse_mode="Markdown")

# ============== HISTORY ==============
async def history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_currency = Database.get_user_currency(user_id)
    currency_symbol = CURRENCIES.get(user_currency, "$")
    page = 1
    if context.args:
        try:
            page = max(1, int(context.args[0]))
        except ValueError:
            pass
    
    per_page = 10
    expenses = Database.get_expenses(user_id, days=90)
    
    if not expenses:
        await update.message.reply_text("📜 No transactions found.")
        return
    
    total_pages = (len(expenses) + per_page - 1) // per_page
    page = min(page, total_pages)
    start_idx = (page - 1) * per_page
    page_expenses = expenses[start_idx:start_idx + per_page]
    
    message = f"📜 *Recent Transactions* (Page {page}/{total_pages})\n\n"
    for exp in page_expenses:
        exp_id, _, main_cat, sub_cat, amount, _, _, description, date = exp
        date_str = datetime.strptime(date, "%Y-%m-%d %H:%M:%S").strftime("%m/%d %H:%M")
        desc_text = f" - {description[:15]}..." if description and len(description) > 15 else (f" - {description}" if description else "")
        message += f"`#{exp_id}` {date_str}\n{sub_cat} | {currency_symbol}{amount:.2f}{desc_text}\n\n"
    
    if total_pages > 1:
        message += f"_Use /history {page+1} for next page_"
    await update.message.reply_text(message, parse_mode="Markdown")

# ============== CHARTS ==============
async def chart_pie(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_currency = Database.get_user_currency(user_id)
    currency_symbol = CURRENCIES.get(user_currency, "$")
    days = 30
    if context.args:
        try:
            days = int(context.args[0])
        except ValueError:
            pass
    
    spending = Database.get_spending_by_main_category(user_id, days)
    if not spending:
        await update.message.reply_text("📊 No data available.")
        return
    
    await update.message.reply_text("📊 Generating chart...")
    data = [(cat, amount) for cat, amount, _ in spending]
    chart = ChartGenerator.create_pie_chart(data, f"Spending (Last {days} Days)", currency_symbol)
    if chart:
        await update.message.reply_photo(photo=InputFile(chart, filename="chart.png"), caption=f"📊 Spending breakdown ({days} days)")

async def chart_bar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_currency = Database.get_user_currency(user_id)
    currency_symbol = CURRENCIES.get(user_currency, "$")
    days = 30
    if context.args:
        try:
            days = int(context.args[0])
        except ValueError:
            pass
    
    spending = Database.get_spending_by_main_category(user_id, days)
    if not spending:
        await update.message.reply_text("📊 No data available.")
        return
    
    await update.message.reply_text("📊 Generating chart...")
    data = [(cat, amount) for cat, amount, _ in spending]
    chart = ChartGenerator.create_bar_chart(data, f"Spending (Last {days} Days)", currency_symbol)
    if chart:
        await update.message.reply_photo(photo=InputFile(chart, filename="barchart.png"))

async def chart_trend(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_currency = Database.get_user_currency(user_id)
    currency_symbol = CURRENCIES.get(user_currency, "$")
    days = 30
    if context.args:
        try:
            days = int(context.args[0])
        except ValueError:
            pass
    
    daily_data = Database.get_daily_spending(user_id, days)
    if not daily_data or len(daily_data) < 2:
        await update.message.reply_text("📈 Not enough data (need 2+ days).")
        return
    
    await update.message.reply_text("📈 Generating trend...")
    chart = ChartGenerator.create_line_chart(daily_data, f"Daily Trend ({days} Days)", currency_symbol)
    if chart:
        total = sum(a for _, a in daily_data)
        await update.message.reply_photo(photo=InputFile(chart, filename="trend.png"), caption=f"📈 Total: {currency_symbol}{total:,.2f}")

async def monthly_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_currency = Database.get_user_currency(user_id)
    currency_symbol = CURRENCIES.get(user_currency, "$")
    now = datetime.now()
    month, year = now.month, now.year
    if context.args:
        try:
            if len(context.args) >= 2:
                month, year = int(context.args[0]), int(context.args[1])
            else:
                month = int(context.args[0])
        except ValueError:
            pass
    
    spending = Database.get_spending_by_main_category(user_id, month=month, year=year)
    month_name = datetime(year, month, 1).strftime("%B %Y")
    
    if not spending:
        await update.message.reply_text(f"📋 *Monthly Report: {month_name}*\n\nNo expenses.", parse_mode="Markdown")
        return
    
    total = sum(amount for _, amount, _ in spending)
    message = f"📋 *Monthly Report: {month_name}*\n\n*Breakdown:*\n{'─'*25}\n"
    
    for category, amount, count in spending:
        pct = (amount / total) * 100
        message += f"\n{category}\n  {currency_symbol}{amount:,.2f} ({pct:.1f}%) • {count} txn\n"
    
    message += f"\n{'━'*25}\n💰 *Total: {currency_symbol}{total:,.2f}*"
    await update.message.reply_text(message, parse_mode="Markdown")
    
    data = [(cat, amount) for cat, amount, _ in spending]
    chart = ChartGenerator.create_pie_chart(data, f"Spending - {month_name}", currency_symbol)
    if chart:
        await update.message.reply_photo(photo=InputFile(chart, filename="report.png"))

# ============== BUDGETS ==============
async def set_budget_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = []
    row = []
    for main_cat in CATEGORIES.keys():
        row.append(InlineKeyboardButton(main_cat, callback_data=f"budgetmain_{main_cat}"))
        if len(row) == 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    await update.message.reply_text("💵 *Set Budget*\n\nSelect category:", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    return BUDGET_CATEGORY

async def budget_main_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    main_category = query.data.replace("budgetmain_", "")
    context.user_data["budget_main"] = main_category
    
    keyboard = [[InlineKeyboardButton(f"📊 Entire {main_category}", callback_data=f"budgetfor_main_{main_category}")]]
    for sub in CATEGORIES[main_category]:
        keyboard.append([InlineKeyboardButton(sub, callback_data=f"budgetfor_sub_{sub}")])
    keyboard.append([InlineKeyboardButton("⬅️ Back", callback_data="budget_back")])
    
    await query.edit_message_text(f"*{main_category}*\n\nSet budget for:", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    return BUDGET_SUBCATEGORY

async def budget_back(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    keyboard = []
    row = []
    for main_cat in CATEGORIES.keys():
        row.append(InlineKeyboardButton(main_cat, callback_data=f"budgetmain_{main_cat}"))
        if len(row) == 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    await query.edit_message_text("💵 *Set Budget*\n\nSelect category:", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    return BUDGET_CATEGORY

async def budget_category_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data.replace("budgetfor_", "")
    if data.startswith("main_"):
        context.user_data["budget_category"] = data.replace("main_", "")
        context.user_data["budget_type"] = "main"
    else:
        context.user_data["budget_category"] = data.replace("sub_", "")
        context.user_data["budget_type"] = "sub"
    
    user_currency = Database.get_user_currency(update.effective_user.id)
    currency_symbol = CURRENCIES.get(user_currency, "$")
    category = context.user_data["budget_category"]
    current = Database.get_budget(update.effective_user.id, category)
    current_text = f"\nCurrent: {currency_symbol}{current:,.2f}" if current else ""
    
    await query.edit_message_text(f"*{category}*{current_text}\n\nEnter monthly limit ({currency_symbol}):", parse_mode="Markdown")
    return BUDGET_AMOUNT

async def budget_amount_entered(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        amount = float(update.message.text.replace(",", "."))
        if amount <= 0:
            raise ValueError
        
        user_id = update.effective_user.id
        category = context.user_data["budget_category"]
        cat_type = context.user_data["budget_type"]
        user_currency = Database.get_user_currency(user_id)
        currency_symbol = CURRENCIES.get(user_currency, "$")
        
        Database.set_budget(user_id, category, amount, cat_type)
        spent = Database.get_current_month_category_spending(user_id, category if cat_type == "sub" else None, category if cat_type == "main" else None)
        
        await update.message.reply_text(
            f"✅ *Budget Set!*\n\nCategory: {category}\nLimit: {currency_symbol}{amount:,.2f}\nSpent: {currency_symbol}{spent:,.2f}\nRemaining: {currency_symbol}{amount-spent:,.2f}",
            parse_mode="Markdown"
        )
        context.user_data.clear()
        return ConversationHandler.END
    except ValueError:
        await update.message.reply_text("❌ Enter a valid number:")
        return BUDGET_AMOUNT

async def view_budgets(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_currency = Database.get_user_currency(user_id)
    currency_symbol = CURRENCIES.get(user_currency, "$")
    budgets = Database.get_budgets(user_id)
    
    if not budgets:
        await update.message.reply_text("💵 No budgets set.\n\nUse /setbudget to create one.")
        return
    
    message = "💵 *Your Budgets*\n\n"
    spending_data = {}
    
    for category, data in budgets.items():
        if data["type"] == "sub":
            spent = Database.get_current_month_category_spending(user_id, category)
        else:
            spent = Database.get_current_month_category_spending(user_id, None, category)
        spending_data[category] = spent
        
        limit = data["limit"]
        remaining = limit - spent
        percentage = (spent / limit) * 100
        bar_length = min(int(percentage / 5), 20)
        
        if percentage > 100:
            bar = "🔴" * 20
            status = "🚨"
        elif percentage > 80:
            bar = "🟡" * bar_length + "⚪" * (20 - bar_length)
            status = "⚠️"
        else:
            bar = "🟢" * bar_length + "⚪" * (20 - bar_length)
            status = "✅"
        
        message += f"{status} *{category}*\n{bar}\nSpent: {currency_symbol}{spent:,.2f} / {currency_symbol}{limit:,.2f} ({percentage:.0f}%)\nRemaining: {currency_symbol}{remaining:,.2f}\n\n"
    
    await update.message.reply_text(message, parse_mode="Markdown")
    
    chart = ChartGenerator.create_budget_chart(budgets, spending_data, currency_symbol)
    if chart:
        await update.message.reply_photo(photo=InputFile(chart, filename="budgets.png"))

async def delete_budget_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    budgets = Database.get_budgets(update.effective_user.id)
    if not budgets:
        await update.message.reply_text("No budgets to delete.")
        return
    
    keyboard = [[InlineKeyboardButton(cat, callback_data=f"delbudget_{cat}")] for cat in budgets]
    keyboard.append([InlineKeyboardButton("❌ Cancel", callback_data="delbudget_cancel")])
    await update.message.reply_text("Select budget to delete:", reply_markup=InlineKeyboardMarkup(keyboard))

async def delete_budget_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.data == "delbudget_cancel":
        await query.edit_message_text("❌ Cancelled.")
        return
    
    category = query.data.replace("delbudget_", "")
    if Database.delete_budget(update.effective_user.id, category):
        await query.edit_message_text(f"✅ Budget for {category} deleted.")
    else:
        await query.edit_message_text("❌ Budget not found.")

# ============== CURRENCY ==============
async def currency_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_currency = Database.get_user_currency(update.effective_user.id)
    keyboard = []
    row = []
    for code, symbol in CURRENCIES.items():
        text = f"{symbol} {code}" + (" ✓" if code == user_currency else "")
        row.append(InlineKeyboardButton(text, callback_data=f"setcur_{code}"))
        if len(row) == 3:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    
    await update.message.reply_text(f"🌍 *Currency Settings*\n\nCurrent: {user_currency}\n\nSelect new:", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def set_currency_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    currency = query.data.replace("setcur_", "")
    Database.set_user_currency(update.effective_user.id, currency)
    await query.edit_message_text(f"✅ Currency: {currency} ({CURRENCIES[currency]})")

async def convert_currency(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args or len(context.args) < 3:
        await update.message.reply_text("💱 Usage: `/convert 100 USD EUR`", parse_mode="Markdown")
        return
    try:
        amount = float(context.args[0])
        from_cur, to_cur = context.args[1].upper(), context.args[2].upper()
        if from_cur not in CURRENCIES or to_cur not in CURRENCIES:
            await update.message.reply_text("❌ Invalid currency.")
            return
        result = await CurrencyConverter.convert(amount, from_cur, to_cur)
        await update.message.reply_text(f"💱 {CURRENCIES[from_cur]}{amount:,.2f} {from_cur} = {CURRENCIES[to_cur]}{result:,.2f} {to_cur}", parse_mode="Markdown")
    except ValueError:
        await update.message.reply_text("❌ Invalid amount.")

# ============== EXPORT ==============
async def export_csv(update: Update, context: ContextTypes.DEFAULT_TYPE):
    expenses = Database.get_expenses(update.effective_user.id)
    if not expenses:
        await update.message.reply_text("📤 No expenses to export.")
        return
    await update.message.reply_text("📤 Generating CSV...")
    csv_file = Exporter.to_csv(expenses, Database.get_user_currency(update.effective_user.id))
    if csv_file:
        await update.message.reply_document(document=InputFile(csv_file, filename=f"expenses_{datetime.now().strftime('%Y%m%d')}.csv"), caption=f"📤 {len(expenses)} transactions")

async def export_excel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_currency = Database.get_user_currency(user_id)
    expenses = Database.get_expenses(user_id)
    spending = Database.get_spending_by_main_category(user_id)
    if not expenses:
        await update.message.reply_text("📤 No expenses to export.")
        return
    await update.message.reply_text("📤 Generating Excel...")
    excel_file = Exporter.to_excel(expenses, spending, user_currency, CURRENCIES.get(user_currency, "$"))
    if excel_file:
        await update.message.reply_document(document=InputFile(excel_file, filename=f"expenses_{datetime.now().strftime('%Y%m%d')}.xlsx"), caption=f"📤 {len(expenses)} transactions\n4 sheets included")

# ============== DELETE & CLEAR ==============
async def delete_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.args:
        try:
            expense_id = int(context.args[0])
            if Database.delete_expense(expense_id, update.effective_user.id):
                await update.message.reply_text(f"✅ Expense #{expense_id} deleted.")
            else:
                await update.message.reply_text("❌ Not found.")
        except ValueError:
            await update.message.reply_text("❌ Usage: /delete <id>")
    else:
        await update.message.reply_text("📝 Usage: `/delete <id>`\n\nUse /history to see IDs.", parse_mode="Markdown")

async def clear_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [[InlineKeyboardButton("✅ Yes, delete all", callback_data="clear_confirm"), InlineKeyboardButton("❌ Cancel", callback_data="clear_cancel")]]
    await update.message.reply_text("⚠️ *DELETE ALL DATA?*\n\nThis cannot be undone!", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def clear_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.data == "clear_confirm":
        Database.clear_all_expenses(update.effective_user.id)
        await query.edit_message_text("✅ All data deleted.")
    else:
        await query.edit_message_text("❌ Cancelled.")

# ============== MAIN ==============
def main():
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()
    
    add_conv = ConversationHandler(
        entry_points=[CommandHandler("add", add_start)],
        states={
            MAIN_CATEGORY: [CallbackQueryHandler(main_category_selected, pattern="^maincat_")],
            SUB_CATEGORY: [CallbackQueryHandler(sub_category_selected, pattern="^subcat_"), CallbackQueryHandler(back_to_main_categories, pattern="^back_to_main$")],
            AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, amount_entered)],
            DESCRIPTION: [CommandHandler("skip", skip_description), MessageHandler(filters.TEXT & ~filters.COMMAND, description_entered)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )
    
    budget_conv = ConversationHandler(
        entry_points=[CommandHandler("setbudget", set_budget_start)],
        states={
            BUDGET_CATEGORY: [CallbackQueryHandler(budget_main_selected, pattern="^budgetmain_")],
            BUDGET_SUBCATEGORY: [CallbackQueryHandler(budget_category_selected, pattern="^budgetfor_"), CallbackQueryHandler(budget_back, pattern="^budget_back$")],
            BUDGET_AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, budget_amount_entered)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )
    
    app.add_handler(add_conv)
    app.add_handler(budget_conv)
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("quick", quick_help))
    app.add_handler(CommandHandler("categories", show_categories))
    app.add_handler(CommandHandler("today", view_today))
    app.add_handler(CommandHandler("week", view_week))
    app.add_handler(CommandHandler("month", view_month))
    app.add_handler(CommandHandler("year", view_year))
    app.add_handler(CommandHandler("all", view_all))
    app.add_handler(CommandHandler("detailed", view_detailed))
    app.add_handler(CommandHandler("history", history))
    app.add_handler(CallbackQueryHandler(view_category_details, pattern="^details_"))
    app.add_handler(CommandHandler("chart", chart_pie))
    app.add_handler(CommandHandler("barchart", chart_bar))
    app.add_handler(CommandHandler("trend", chart_trend))
    app.add_handler(CommandHandler("report", monthly_report))
    app.add_handler(CommandHandler("budgets", view_budgets))
    app.add_handler(CommandHandler("deletebudget", delete_budget_command))
    app.add_handler(CallbackQueryHandler(delete_budget_callback, pattern="^delbudget_"))
    app.add_handler(CommandHandler("currency", currency_command))
    app.add_handler(CommandHandler("convert", convert_currency))
    app.add_handler(CallbackQueryHandler(set_currency_callback, pattern="^setcur_"))
    app.add_handler(CommandHandler("export", export_csv))
    app.add_handler(CommandHandler("exportexcel", export_excel))
    app.add_handler(CommandHandler("delete", delete_command))
    app.add_handler(CommandHandler("clear", clear_command))
    app.add_handler(CallbackQueryHandler(clear_callback, pattern="^clear_"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, quick_add))
    
    print("🤖 Expense Tracker Bot is running!")
    print("Press Ctrl+C to stop.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()