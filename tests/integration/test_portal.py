from uuid import uuid4


def borrow(a, book=1, request_id=None):
    return a["client"].post("/api/loans", json={"book_id": book, "request_id": request_id or uuid4().hex}, headers=a["headers"])


def test_catalog_filters_and_details(account):
    a = account()
    response = a["client"].get("/api/books", params={"q": "三体"})
    assert response.status_code == 200 and response.json()["total"] == 1
    assert response.json()["items"][0]["id"] == 2
    assert a["client"].get("/api/books/99999").status_code == 404
    assert a["client"].get("/api/books", params={"page_size": 1000}).status_code == 422
    assert a["client"].get("/api/books", params={"category_id": 2}).json()["total"] == 1
    assert all(b["available_copies"] > 0 for b in a["client"].get("/api/books?available_only=true").json()["items"])


def test_reader_flow_replay_isolation_and_double_return(account):
    a, b = account(), account()
    key = uuid4().hex
    response = borrow(a, request_id=key)
    assert response.status_code == 201, response.text
    loan = response.json()
    assert borrow(a, request_id=key).json()["id"] == loan["id"]
    assert borrow(a).json()["error"]["code"] == "DUPLICATE_LOAN"
    assert a["client"].get("/api/loans/mine").json()["total"] == 1
    assert b["client"].get("/api/loans/mine").json()["total"] == 0
    assert b["client"].post(f"/api/loans/{loan['id']}/return", headers=b["headers"]).status_code == 404
    assert a["client"].get(f"/api/loans/mine?reader_id={b['user']['id']}").status_code == 403
    renew = a["client"].post(f"/api/loans/{loan['id']}/renew", headers=a["headers"])
    assert renew.status_code == 200 and renew.json()["due_at"] > loan["due_at"]
    assert a["client"].post(f"/api/loans/{loan['id']}/renew", headers=a["headers"]).status_code == 409
    assert a["client"].post(f"/api/loans/{loan['id']}/return", headers=a["headers"]).status_code == 200
    before = a["client"].get("/api/books/1").json()["available_copies"]
    assert a["client"].post(f"/api/loans/{loan['id']}/return", headers=a["headers"]).status_code == 409
    assert a["client"].get("/api/books/1").json()["available_copies"] == before


def test_spoofed_reader_and_unavailable_semantic(account):
    a, b = account(), account()
    r = a["client"].post("/api/loans", json={"book_id": 1, "request_id": uuid4().hex, "reader_id": b["user"]["id"]}, headers=a["headers"])
    assert r.status_code == 403
    r = a["client"].post("/api/search/semantic", json={"query": "人工智能的科幻小说"}, headers=a["headers"])
    assert r.status_code == 503 and r.json()["error"]["code"] == "MODULE_NOT_CONNECTED"
    assert a["client"].get("/api/books").status_code == 200


def test_eligibility_quota_and_no_stock(account):
    a = account(eligible=False)
    assert borrow(a).json()["error"]["code"] == "READER_INELIGIBLE"
    a = account(max_loans=1)
    assert borrow(a, book=3).status_code == 201
    assert borrow(a, book=2).json()["error"]["code"] == "LOAN_LIMIT"
    loan = a["client"].get("/api/loans/mine").json()["items"][0]
    assert a["client"].post(f"/api/loans/{loan['id']}/return", headers=a["headers"]).status_code == 200
    assert borrow(a, book=4).json()["error"]["code"] == "OUT_OF_STOCK"


def test_demo_label_is_explicit(anonymous):
    response = anonymous.get("/api/system").json()
    assert response["identity_storage"] == "seekdb-sql" and response["demo"] is True
    assert response["components"] == {"catalog": "demo", "loans": "demo", "search": "unavailable"}
