"""Paiement à la main pendant la panne PayDunya : numéros affichés, aucune facture créée."""
import pytest

import config
import paiement
from fakes import sqlite_license_manager
from pay_fakes import FakePayDunya


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "MANUAL_PAYMENT", True)
    pd = FakePayDunya()
    app = paiement.create_app(lm=sqlite_license_manager(tmp_path / "lm.db"), paydunya=pd, send_license=lambda *a: None)
    app.config["TESTING"] = True
    return app.test_client()


def test_page_shows_numbers_prices_and_no_form(client):
    html = client.get("/paiement").get_data(as_text=True).replace("\u00a0", " ")
    for _service, number in config.MANUAL_PAYMENT_NUMBERS:
        assert number in html
    for plan in paiement.PLANS.values():
        assert plan["label"] in html
    assert config.SELLER_EMAIL in html
    assert 'action="/payer"' not in html


def test_stale_form_creates_no_invoice(client):
    response = client.post("/payer", data={"plan": "monthly", "email": "a@example.com", "accept": "1"},
                           headers={"Origin": "http://localhost"})
    assert response.status_code == 303
    assert response.headers["Location"].endswith("/paiement")
