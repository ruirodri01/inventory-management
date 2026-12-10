"""
Tests for restocking API endpoints.
"""
from datetime import datetime

import pytest

import main


@pytest.fixture(autouse=True)
def clear_restock_orders():
    """Submitted orders are shared in memory, so reset them around each test."""
    main.restock_orders.clear()
    yield
    main.restock_orders.clear()


class TestRestockRecommendations:
    """Test suite for restocking recommendations."""

    def test_zero_budget_recommends_nothing(self, client):
        """Test that a zero budget yields no items."""
        data = client.get("/api/restocking/recommendations?budget=0").json()
        assert data["items"] == []
        assert data["total_cost"] == 0
        assert data["full_restock_cost"] > 0

    @pytest.mark.parametrize("budget", [100, 5000, 20000, 1000000])
    def test_recommendation_stays_within_budget(self, client, budget):
        """Test that totals add up and never exceed the budget."""
        response = client.get(f"/api/restocking/recommendations?budget={budget}")
        assert response.status_code == 200

        data = response.json()
        assert data["total_cost"] <= budget
        assert abs(sum(i["line_total"] for i in data["items"]) - data["total_cost"]) < 0.01
        assert abs(data["total_cost"] + data["remaining_budget"] - budget) < 0.01
        for item in data["items"]:
            assert 0 < item["quantity"] <= item["needed_quantity"]

    def test_recommendations_ranked_by_demand_growth(self, client):
        """Test that the fastest-growing items come first."""
        data = client.get("/api/restocking/recommendations?budget=1000000").json()
        growth = [i["demand_growth_pct"] for i in data["items"]]
        assert growth == sorted(growth, reverse=True)

    def test_full_budget_covers_every_shortfall(self, client):
        """Test that the full restock cost buys every needed unit."""
        full = client.get("/api/restocking/recommendations").json()["full_restock_cost"]
        data = client.get(f"/api/restocking/recommendations?budget={full}").json()
        assert all(i["quantity"] == i["needed_quantity"] for i in data["items"])
        assert data["remaining_budget"] == 0

    def test_well_stocked_item_not_recommended(self, client):
        """Test that stock on hand above the forecast excludes an item."""
        data = client.get("/api/restocking/recommendations?budget=1000000").json()
        assert "PSU-501" not in [i["sku"] for i in data["items"]]

    def test_negative_budget_rejected(self, client):
        """Test validation of a negative budget."""
        response = client.get("/api/restocking/recommendations?budget=-1")
        assert response.status_code == 422


class TestRestockOrders:
    """Test suite for submitting restocking orders."""

    def test_create_order_appears_in_list(self, client):
        """Test that a submitted order can be retrieved."""
        response = client.post("/api/restocking/orders", json={"budget": 20000})
        assert response.status_code == 201

        order = response.json()
        assert order["status"] == "Submitted"
        assert order["total_value"] <= 20000
        assert client.get("/api/restocking/orders").json() == [order]

    def test_order_lead_time_is_slowest_item(self, client):
        """Test lead time and expected delivery date."""
        order = client.post("/api/restocking/orders", json={"budget": 20000}).json()
        assert order["lead_time_days"] == max(i["lead_time_days"] for i in order["items"])

        placed = datetime.fromisoformat(order["order_date"])
        expected = datetime.fromisoformat(order["expected_delivery"])
        assert (expected - placed).days == order["lead_time_days"]

    def test_order_numbers_are_unique(self, client):
        """Test that each order gets its own number."""
        first = client.post("/api/restocking/orders", json={"budget": 5000}).json()
        second = client.post("/api/restocking/orders", json={"budget": 5000}).json()
        assert first["order_number"] != second["order_number"]

    @pytest.mark.parametrize("budget,status", [(1, 400), (0, 422), (-5, 422)])
    def test_invalid_budget_creates_no_order(self, client, budget, status):
        """Test that unusable budgets are rejected."""
        response = client.post("/api/restocking/orders", json={"budget": budget})
        assert response.status_code == status
        assert client.get("/api/restocking/orders").json() == []

    def test_restock_orders_do_not_change_customer_orders(self, client):
        """Test that restocking orders stay separate from /api/orders."""
        before = len(client.get("/api/orders").json())
        client.post("/api/restocking/orders", json={"budget": 5000})
        assert len(client.get("/api/orders").json()) == before
