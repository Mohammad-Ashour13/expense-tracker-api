import uuid

import pytest

VALID = {
    "title": "Flutter Course",
    "amount": 19.99,
    "date": "2026-03-01",
    "category": "work",
}


def create(client, headers, **overrides):
    response = client.post("/expenses", json={**VALID, **overrides}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/expenses"),
        ("POST", "/expenses"),
        ("GET", f"/expenses/{uuid.uuid4()}"),
        ("PUT", f"/expenses/{uuid.uuid4()}"),
        ("DELETE", f"/expenses/{uuid.uuid4()}"),
    ],
)
def test_expense_routes_require_authentication(client, method, path):
    response = client.request(method, path, json=VALID)
    assert response.status_code == 401


def test_create_returns_201_with_server_generated_id(client, auth_headers):
    body = create(client, auth_headers)
    assert uuid.UUID(body["id"])
    assert body["title"] == "Flutter Course"
    assert body["date"] == "2026-03-01"
    assert body["category"] == "work"


def test_amount_is_returned_as_json_number_not_string(client, auth_headers):
    body = create(client, auth_headers, amount=19.99)
    assert isinstance(body["amount"], float)
    assert body["amount"] == 19.99
    fetched = client.get(f"/expenses/{body['id']}", headers=auth_headers).json()
    assert isinstance(fetched["amount"], float)
    assert fetched["amount"] == 19.99


def test_amount_is_rounded_to_two_decimals(client, auth_headers):
    assert create(client, auth_headers, amount=15.699)["amount"] == 15.7


def test_title_is_trimmed(client, auth_headers):
    assert create(client, auth_headers, title="  Cinema  ")["title"] == "Cinema"


def test_integer_amount_is_accepted(client, auth_headers):
    assert create(client, auth_headers, amount=20)["amount"] == 20.0


@pytest.mark.parametrize(
    "overrides",
    [
        {"amount": 0},
        {"amount": -5},
        {"amount": 0.001},
        {"amount": "abc"},
        {"amount": 1e12},
        {"title": ""},
        {"title": "   "},
        {"title": "x" * 51},
        {"category": "invalid"},
        {"date": "not-a-date"},
    ],
)
def test_create_rejects_invalid_input(client, auth_headers, overrides):
    response = client.post(
        "/expenses", json={**VALID, **overrides}, headers=auth_headers
    )
    assert response.status_code == 422


@pytest.mark.parametrize("missing", ["title", "amount", "date", "category"])
def test_create_rejects_missing_fields(client, auth_headers, missing):
    payload = {key: value for key, value in VALID.items() if key != missing}
    response = client.post("/expenses", json=payload, headers=auth_headers)
    assert response.status_code == 422


def test_list_is_empty_for_new_user(client, auth_headers):
    response = client.get("/expenses", headers=auth_headers)
    assert response.status_code == 200
    assert response.json() == []


def test_list_is_sorted_by_date_newest_first(client, auth_headers):
    create(client, auth_headers, title="old", date="2026-01-01")
    create(client, auth_headers, title="new", date="2026-03-01")
    create(client, auth_headers, title="mid", date="2026-02-01")
    titles = [e["title"] for e in client.get("/expenses", headers=auth_headers).json()]
    assert titles == ["new", "mid", "old"]


def test_list_filters_by_category(client, auth_headers):
    create(client, auth_headers, title="a", category="food")
    create(client, auth_headers, title="b", category="work")
    response = client.get("/expenses", params={"category": "food"}, headers=auth_headers)
    assert [e["title"] for e in response.json()] == ["a"]


def test_list_rejects_unknown_category_filter(client, auth_headers):
    response = client.get("/expenses", params={"category": "x"}, headers=auth_headers)
    assert response.status_code == 422


def test_list_filters_by_date_range_inclusive(client, auth_headers):
    for day in ("2026-01-01", "2026-02-01", "2026-03-01"):
        create(client, auth_headers, title=day, date=day)
    response = client.get(
        "/expenses",
        params={"date_from": "2026-01-15", "date_to": "2026-03-01"},
        headers=auth_headers,
    )
    assert [e["title"] for e in response.json()] == ["2026-03-01", "2026-02-01"]


def test_list_supports_limit_and_offset(client, auth_headers):
    for index in range(5):
        create(client, auth_headers, title=f"e{index}", date=f"2026-01-0{index + 1}")
    response = client.get(
        "/expenses", params={"limit": 2, "offset": 1}, headers=auth_headers
    )
    assert [e["title"] for e in response.json()] == ["e3", "e2"]


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 501}, {"offset": -1}])
def test_list_rejects_out_of_range_paging(client, auth_headers, params):
    response = client.get("/expenses", params=params, headers=auth_headers)
    assert response.status_code == 422


def test_get_returns_one_expense(client, auth_headers):
    created = create(client, auth_headers)
    response = client.get(f"/expenses/{created['id']}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json() == created


def test_get_unknown_id_returns_404(client, auth_headers):
    response = client.get(f"/expenses/{uuid.uuid4()}", headers=auth_headers)
    assert response.status_code == 404


def test_get_malformed_id_returns_422(client, auth_headers):
    assert client.get("/expenses/not-a-uuid", headers=auth_headers).status_code == 422


def test_put_replaces_all_fields(client, auth_headers):
    created = create(client, auth_headers)
    updated_payload = {
        "title": "Cinema",
        "amount": 15.69,
        "date": "2026-03-02",
        "category": "leisure",
    }
    response = client.put(
        f"/expenses/{created['id']}", json=updated_payload, headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json() == {"id": created["id"], **updated_payload}
    fetched = client.get(f"/expenses/{created['id']}", headers=auth_headers).json()
    assert fetched == response.json()


def test_put_unknown_id_returns_404(client, auth_headers):
    response = client.put(f"/expenses/{uuid.uuid4()}", json=VALID, headers=auth_headers)
    assert response.status_code == 404


def test_put_rejects_invalid_input(client, auth_headers):
    created = create(client, auth_headers)
    response = client.put(
        f"/expenses/{created['id']}", json={**VALID, "amount": -1}, headers=auth_headers
    )
    assert response.status_code == 422


def test_delete_removes_expense(client, auth_headers):
    created = create(client, auth_headers)
    response = client.delete(f"/expenses/{created['id']}", headers=auth_headers)
    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/expenses/{created['id']}", headers=auth_headers).status_code == 404


def test_delete_unknown_id_returns_404(client, auth_headers):
    response = client.delete(f"/expenses/{uuid.uuid4()}", headers=auth_headers)
    assert response.status_code == 404


def test_users_only_see_their_own_expenses(client, auth_headers, other_headers):
    create(client, auth_headers, title="alice-only")
    assert client.get("/expenses", headers=other_headers).json() == []


def test_other_users_expense_is_not_found_for_get_put_delete(
    client, auth_headers, other_headers
):
    created = create(client, auth_headers)
    path = f"/expenses/{created['id']}"
    assert client.get(path, headers=other_headers).status_code == 404
    assert client.put(path, json=VALID, headers=other_headers).status_code == 404
    assert client.delete(path, headers=other_headers).status_code == 404
    still_there = client.get(path, headers=auth_headers)
    assert still_there.status_code == 200
    assert still_there.json() == created
