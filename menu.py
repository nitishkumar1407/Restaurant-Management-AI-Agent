# "Dish:price in rupees:portions in stock"
_RAW = {
 "Starters": "Paneer Tikka:260:15, Chicken Tikka:320:15, Veg Spring Roll:180:20, Hara Bhara Kabab:210:15, Chicken 65:290:15, French Fries:140:25",
 "Soups": "Tomato Soup:130:20, Sweet Corn Soup:140:20, Hot and Sour Soup:150:20",
 "Main course": "Paneer Butter Masala:290:15, Dal Makhani:240:20, Palak Paneer:270:15, Chana Masala:210:20, Butter Chicken:380:15, Chicken Curry:340:15, Mutton Rogan Josh:460:10",
 "Breads": "Tandoori Roti:30:30, Butter Naan:60:30, Garlic Naan:75:30, Lachha Paratha:65:25",
 "Rice and biryani": "Jeera Rice:170:25, Veg Biryani:260:20, Chicken Biryani:340:20, Veg Fried Rice:200:20",
 "South Indian": "Masala Dosa:150:20, Plain Dosa:110:20, Idli Sambar:90:30, Medu Vada:100:25",
 "Pizza, burgers and pasta": "Pizza:300:12, Burger:160:15, Pasta:240:12, Sandwich:130:20",
 "Desserts": "Gulab Jamun:90:30, Rasmalai:120:20, Brownie with Ice Cream:190:12, Ice Cream:100:25",
 "Drinks": "Masala Chai:40:30, Cold Coffee:130:20, Sweet Lassi:90:25, Fresh Lime Soda:80:30, Mango Shake:140:15",
}
CATEGORIES, PRICES, STOCK = {}, {}, {}
for category, items in _RAW.items():
    for item in items.split(", "):
        name, price, stock = item.split(":")
        CATEGORIES.setdefault(category, []).append(name)
        PRICES[name], STOCK[name] = int(price), int(stock)
