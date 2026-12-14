def search(client, **params):
    r = client.get("/api/compare/search", params=params)
    assert r.status_code == 200
    return r.json()


def by_name(data, name):
    return next(i for i in data["items"] if i["name"].lower().startswith(name.lower()))


def test_sample_data_prices_and_lowest_highlight(client):
    milk = by_name(search(client, q="amul milk"), "Amul Milk")
    prices = {o["platform_slug"]: o["price"] for o in milk["offers"]}
    assert prices["blinkit"] == 34 and prices["zepto"] == 32           # brief's sample data
    lowest = [o for o in milk["offers"] if o["is_lowest"]]
    assert len(lowest) == 1 and lowest[0]["platform_slug"] == "zepto"
    # oil: Blinkit 145 vs Zepto 149 -> cheaper on Blinkit among those two
    oil = {o["platform_slug"]: o["price"] for o in by_name(search(client, q="fortune oil"), "Fortune")["offers"]}
    assert oil["blinkit"] < oil["zepto"]


def test_products_with_different_titles_are_merged(client):
    atta = search(client, q="aashirvaad atta")
    assert atta["total"] == 1                                         # not split into two catalog items
    assert len(atta["items"][0]["offers"]) == 4


def test_out_of_stock_never_highlighted(client):
    atta = by_name(search(client, q="aashirvaad atta"), "Aashirvaad")
    oos = next(o for o in atta["offers"] if o["platform_slug"] == "instamart")
    assert oos["in_stock"] is False and oos["is_lowest"] is False


def test_sort_filter(client):
    asc = [i["lowest_price"] for i in search(client, sort="price_asc")["items"]]
    assert asc == sorted(asc)
    desc = [i["lowest_price"] for i in search(client, sort="price_desc")["items"]]
    assert desc == sorted(desc, reverse=True)
    cheap = search(client, max_price=30)
    assert cheap["total"] > 0 and all(i["lowest_price"] <= 30 for i in cheap["items"])
    only_zepto = search(client, platform="zepto", q="maggi")
    assert {o["platform_slug"] for o in only_zepto["items"][0]["offers"]} == {"zepto"}


def test_bad_params_rejected(client):
    assert client.get("/api/compare/search", params={"sort": "nope"}).status_code == 422
    assert client.get("/api/compare/search", params={"limit": 0}).status_code == 422
