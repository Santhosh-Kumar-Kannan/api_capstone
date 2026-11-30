def test_root_serves_the_single_page_frontend(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "<title>Expense Tracker</title>" in response.text


def test_api_routes_take_priority_over_the_static_mount(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/categories").json() == []
    assert client.get("/no-such-page").status_code == 404
