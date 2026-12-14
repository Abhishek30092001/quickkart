import httpx
import pytest
from decimal import Decimal

from app.scrapers.html_parse import parse_listing_html
from app.scrapers.http_json import HttpJsonSource
from app.services.ingest import RawOffer, run_source, upsert_offer


def make_source(handler, **kw):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    sleeps = []
    src = HttpJsonSource("https://feed.test/items", "blinkit", client=client, sleep=sleeps.append,
                         min_interval=0, **kw)
    return src, sleeps


def test_pagination_and_malformed_record_skipped():
    pages = {"1": {"items": [{"name": "Amul Milk 500ml", "price": 34}, {"name": "broken"}]},
             "2": {"items": [{"name": "Maggi 70g", "price": "14.00", "in_stock": False}]},
             "3": {"items": []}}
    src, _ = make_source(lambda r: httpx.Response(200, json=pages[r.url.params["page"]]), page_size=2)
    offers = list(src.fetch())
    assert [o.title for o in offers] == ["Amul Milk 500ml", "Maggi 70g"]
    assert offers[1].in_stock is False and offers[1].price == Decimal("14.00")


def test_retry_with_backoff_on_429_then_success():
    calls = []

    def handler(req):
        calls.append(1)
        if len(calls) < 3:
            return httpx.Response(429, headers={"Retry-After": "2"})
        return httpx.Response(200, json={"items": [{"name": "Maggi 70g", "price": 14}]})

    src, sleeps = make_source(handler)
    assert len(list(src.fetch())) == 1
    assert len(calls) == 3 and sum(s >= 2 for s in sleeps) == 2         # honoured Retry-After


def test_gives_up_and_does_not_retry_client_errors():
    src, _ = make_source(lambda r: httpx.Response(500), max_retries=2)
    with pytest.raises(RuntimeError):
        list(src.fetch())
    calls = []
    src, _ = make_source(lambda r: (calls.append(1), httpx.Response(401))[1])
    with pytest.raises(httpx.HTTPStatusError):
        list(src.fetch())
    assert len(calls) == 1


def test_run_source_survives_source_failure(client):
    from app.db import SessionLocal

    class Boom:
        name = "boom"
        def fetch(self):
            yield RawOffer(platform="blinkit", title="Maggi 70g", price=Decimal(15))
            raise RuntimeError("network died")

    with SessionLocal() as db:
        run = run_source(db, Boom())
        assert run.records == 1 and run.errors == 1 and "network died" in run.message


def test_history_only_written_on_change(client):
    from app.db import SessionLocal
    from app.models import PriceHistory
    from sqlalchemy import func, select
    with SessionLocal() as db:
        n = lambda: db.scalar(select(func.count()).select_from(PriceHistory))
        before = n()
        assert upsert_offer(db, RawOffer(platform="blinkit", title="Maggi 70g", price=Decimal(14))) is False
        assert upsert_offer(db, RawOffer(platform="blinkit", title="Maggi 70g", price=Decimal(16))) is True
        db.commit()
        assert n() == before + 1


def test_html_json_ld_and_card_fallback():
    ld = '''<script type="application/ld+json">{"@type":"Product","name":"Tata Salt 1kg","image":"http://i/x.png",
            "offers":{"price":"28","availability":"https://schema.org/OutOfStock"}}</script>'''
    [o] = parse_listing_html(ld, "zepto")
    assert o.title == "Tata Salt 1kg" and o.price == 28 and o.in_stock is False
    cards = '''<div data-product><span class="title">Maggi 70g</span><span data-price="14">₹14</span>
               <span class="mrp">₹15</span><img src="m.png"></div>'''
    [o] = parse_listing_html(cards, "zepto")
    assert o.price == 14 and o.mrp == 15
