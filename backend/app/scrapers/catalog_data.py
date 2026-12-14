"""Demo catalogue (single source of truth for the mock price source and the image fetcher).

(title as listed, category, MRP in rupees, Open Food Facts search words)
Prices per platform are derived deterministically from the MRP in mock.py; the five products from the
assessment brief keep their exact sample prices (see SAMPLE_PRICES).
"""
CATEGORIES = [  # Blinkit-style category names
    "Dairy, Bread & Eggs", "Cold Drinks & Juices", "Snacks & Munchies", "Breakfast & Instant Food",
    "Sweet Tooth", "Bakery & Biscuits", "Tea, Coffee & Health Drinks", "Atta, Rice & Dal",
    "Masala, Oil & More", "Sauces & Spreads", "Personal Care", "Cleaning Essentials",
]

CATALOG = [
    # Dairy, Bread & Eggs
    ("Amul Milk 500ml", "Dairy, Bread & Eggs", 34, "amul taaza milk"),
    ("Amul Butter 100g", "Dairy, Bread & Eggs", 62, "amul butter 100g"),
    ("Amul Cheese Slices 200g", "Dairy, Bread & Eggs", 145, "amul cheese slices"),
    ("Mother Dairy Dahi 400g", "Dairy, Bread & Eggs", 45, "mother dairy dahi"),
    ("Britannia White Bread 400g", "Dairy, Bread & Eggs", 50, "britannia bread"),
    # Cold Drinks & Juices
    ("Coca-Cola 750ml", "Cold Drinks & Juices", 40, "coca cola 750ml"),
    ("Pepsi 750ml", "Cold Drinks & Juices", 40, "pepsi 750ml"),
    ("Sprite 750ml", "Cold Drinks & Juices", 40, "sprite 750ml"),
    ("Maaza Mango Drink 600ml", "Cold Drinks & Juices", 40, "maaza mango"),
    ("Real Fruit Power Mixed Fruit 1L", "Cold Drinks & Juices", 120, "real fruit power mixed fruit"),
    ("Red Bull Energy Drink 250ml", "Cold Drinks & Juices", 125, "red bull energy drink 250ml"),
    # Snacks & Munchies
    ("Lays Classic Salted 52g", "Snacks & Munchies", 20, "lays classic salted"),
    ("Kurkure Masala Munch 90g", "Snacks & Munchies", 20, "kurkure masala munch"),
    ("Bingo Mad Angles 72g", "Snacks & Munchies", 20, "bingo mad angles"),
    ("Haldiram's Aloo Bhujia 200g", "Snacks & Munchies", 60, "haldiram aloo bhujia"),
    ("Pringles Original 107g", "Snacks & Munchies", 110, "pringles original"),
    # Breakfast & Instant Food
    ("Maggi 70g", "Breakfast & Instant Food", 14, "maggi 2 minute noodles masala"),
    ("Yippee Noodles 70g", "Breakfast & Instant Food", 14, "sunfeast yippee noodles magic masala"),
    ("Kellogg's Corn Flakes 475g", "Breakfast & Instant Food", 215, "kellogg's corn flakes"),
    ("Quaker Oats 1kg", "Breakfast & Instant Food", 215, "quaker oats"),
    ("Saffola Oats 400g", "Breakfast & Instant Food", 100, "saffola oats"),
    # Sweet Tooth
    ("Cadbury Dairy Milk Silk 60g", "Sweet Tooth", 85, "cadbury dairy milk silk"),
    ("Nestle KitKat 37g", "Sweet Tooth", 30, "nestle kitkat"),
    ("Snickers 45g", "Sweet Tooth", 40, "snickers"),
    ("Cadbury 5 Star 40g", "Sweet Tooth", 20, "cadbury 5 star"),
    # Bakery & Biscuits
    ("Parle-G Biscuits 250g", "Bakery & Biscuits", 20, "parle-g biscuit 250g"),
    ("Britannia Good Day Cashew 200g", "Bakery & Biscuits", 40, "britannia good day cashew"),
    ("Oreo Original 120g", "Bakery & Biscuits", 40, "oreo original"),
    ("Britannia Marie Gold 250g", "Bakery & Biscuits", 40, "britannia marie gold"),
    ("Sunfeast Dark Fantasy Choco Fills 75g", "Bakery & Biscuits", 45, "sunfeast dark fantasy choco fills"),
    # Tea, Coffee & Health Drinks
    ("Red Label Tea 500g", "Tea, Coffee & Health Drinks", 305, "brooke bond red label tea"),
    ("Tata Tea Premium 500g", "Tea, Coffee & Health Drinks", 290, "tata tea premium"),
    ("Nescafe Classic 50g", "Tea, Coffee & Health Drinks", 180, "nescafe classic coffee"),
    ("Bru Instant Coffee 100g", "Tea, Coffee & Health Drinks", 290, "bru instant coffee"),
    ("Bournvita 500g", "Tea, Coffee & Health Drinks", 250, "cadbury bournvita"),
    ("Horlicks 500g", "Tea, Coffee & Health Drinks", 285, "horlicks classic malt"),
    # Atta, Rice & Dal
    ("Aashirvaad Atta 5kg", "Atta, Rice & Dal", 285, "aashirvaad atta"),
    ("Fortune Chakki Fresh Atta 5kg", "Atta, Rice & Dal", 270, "fortune chakki fresh atta"),
    ("India Gate Basmati Rice 1kg", "Atta, Rice & Dal", 130, "india gate basmati rice"),
    ("Daawat Rozana Basmati Rice 1kg", "Atta, Rice & Dal", 115, "daawat basmati rice"),
    ("Tata Sampann Toor Dal 1kg", "Atta, Rice & Dal", 190, "tata sampann toor dal"),
    # Masala, Oil & More
    ("Fortune Oil 1L", "Masala, Oil & More", 165, "fortune sunflower oil"),
    ("Saffola Gold Oil 1L", "Masala, Oil & More", 215, "saffola gold"),
    ("Tata Salt 1kg", "Masala, Oil & More", 30, "tata salt"),
    ("Everest Tikhalal Chilli Powder 100g", "Masala, Oil & More", 60, "everest tikhalal chilli powder"),
    ("MDH Garam Masala 100g", "Masala, Oil & More", 90, "mdh garam masala"),
    # Sauces & Spreads
    ("Kissan Fresh Tomato Ketchup 950g", "Sauces & Spreads", 165, "kissan fresh tomato ketchup"),
    ("Nutella Hazelnut Spread 350g", "Sauces & Spreads", 399, "nutella 350g"),
    ("Kissan Mixed Fruit Jam 500g", "Sauces & Spreads", 170, "kissan mixed fruit jam"),
    ("Sundrop Peanut Butter 462g", "Sauces & Spreads", 245, "sundrop peanut butter"),
    # Personal Care
    ("Colgate Strong Teeth 200g", "Personal Care", 125, "colgate strong teeth"),
    ("Dettol Handwash 200ml", "Personal Care", 110, "dettol liquid handwash"),
    ("Dove Cream Beauty Bar 100g", "Personal Care", 75, "dove cream beauty bar"),
    ("Head & Shoulders Anti Dandruff Shampoo 340ml", "Personal Care", 450, "head and shoulders shampoo"),
    ("Pears Soap 125g", "Personal Care", 80, "pears soap"),
    # Cleaning Essentials
    ("Surf Excel Easy Wash 1kg", "Cleaning Essentials", 130, "surf excel easy wash"),
    ("Vim Dishwash Gel 500ml", "Cleaning Essentials", 115, "vim dishwash gel"),
    ("Harpic Toilet Cleaner 500ml", "Cleaning Essentials", 100, "harpic toilet cleaner"),
    ("Lizol Floor Cleaner 975ml", "Cleaning Essentials", 215, "lizol floor cleaner"),
]

# Exact figures from the assessment brief (blinkit, zepto) + the extra platforms: platform -> (price, in_stock)
SAMPLE_PRICES = {
    "Amul Milk 500ml": {"blinkit": (34, 1), "zepto": (32, 1), "instamart": (33, 1), "bigbasket": (34, 1)},
    "Tata Salt 1kg": {"blinkit": (28, 1), "zepto": (26, 1), "instamart": (28, 1), "bigbasket": (27, 1)},
    "Aashirvaad Atta 5kg": {"blinkit": (265, 1), "zepto": (259, 1), "instamart": (262, 0), "bigbasket": (268, 1)},
    "Fortune Oil 1L": {"blinkit": (145, 1), "zepto": (149, 1), "instamart": (147, 1), "bigbasket": (141, 1)},
    "Maggi 70g": {"blinkit": (14, 1), "zepto": (15, 1), "instamart": (14, 1), "bigbasket": (14, 1)},
}
# Same product, different wording per platform – exercises product matching.
ALIASES = {
    ("zepto", "Amul Milk 500ml"): "Amul Milk (500 ml)",
    ("instamart", "Amul Milk 500ml"): "AMUL  Milk 500 ML",
    ("zepto", "Tata Salt 1kg"): "Tata Salt 1 kg",
    ("bigbasket", "Aashirvaad Atta 5kg"): "Aashirvaad Whole Wheat Atta 5 kg",
    ("instamart", "Fortune Oil 1L"): "Fortune Oil 1 Litre",
    ("zepto", "Maggi 70g"): "Maggi 70 g",
    ("bigbasket", "Red Label Tea 500g"): "Red Label Tea 0.5 kg",
    ("blinkit", "Quaker Oats 1kg"): "Quaker Oats 1000 g",
}
