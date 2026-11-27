from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.models import Category, Expense

ADD = """
mutation ($input: AddExpenseInput!) {
  addExpense(input: $input) {
    id
    amount
    description
    spentOn
    category { id name }
  }
}
"""

DELETE = "mutation ($id: Int!) { deleteExpense(id: $id) { success } }"


@pytest.fixture
def food(db):
    category = Category(name="Food")
    db.add(category)
    db.commit()
    return category


def run(client, query, variables=None):
    response = client.post("/graphql", json={"query": query, "variables": variables})
    assert response.status_code == 200
    return response.json()


def expense_count(db):
    return db.scalar(select(func.count()).select_from(Expense))


def valid_input(category, **overrides):
    values = {
        "amount": 12.5,
        "description": "Lunch",
        "spentOn": "2026-11-27",
        "categoryId": category.id,
    }
    values.update(overrides)
    return {"input": values}


# addExpense


def test_add_expense_returns_created_expense_with_nested_category(client, db, food):
    body = run(client, ADD, valid_input(food))

    assert body == {
        "data": {
            "addExpense": {
                "id": 1,
                "amount": 12.5,
                "description": "Lunch",
                "spentOn": "2026-11-27",
                "category": {"id": food.id, "name": "Food"},
            }
        }
    }
    saved = db.get(Expense, 1)
    assert saved.amount == Decimal("12.50")
    assert saved.spent_on == date(2026, 11, 27)
    assert saved.category_id == food.id


def test_added_expense_shows_up_in_queries_and_rest(client, food):
    run(client, ADD, valid_input(food))

    listed = run(client, "{ categories { name expenses { description } } }")
    assert listed["data"]["categories"] == [
        {"name": "Food", "expenses": [{"description": "Lunch"}]}
    ]
    assert client.get("/expenses/1").json()["description"] == "Lunch"


def test_add_expense_trims_the_description(client, food):
    body = run(client, ADD, valid_input(food, description="  Lunch  "))

    assert body["data"]["addExpense"]["description"] == "Lunch"


@pytest.mark.parametrize(
    "overrides, field",
    [
        ({"amount": 0}, "amount"),
        ({"amount": -5}, "amount"),
        ({"amount": 1.999}, "amount"),
        ({"description": ""}, "description"),
        ({"description": "   "}, "description"),
        ({"description": "x" * 256}, "description"),
    ],
    ids=["zero", "negative", "three decimals", "empty", "blank", "too long"],
)
def test_add_expense_raises_graphql_error_for_invalid_values(
    client, db, food, overrides, field
):
    body = run(client, ADD, valid_input(food, **overrides))

    assert body["data"] is None
    error = body["errors"][0]
    assert error["message"].startswith(f"{field}: ")
    assert error["extensions"] == {"code": "BAD_USER_INPUT"}
    assert error["path"] == ["addExpense"]
    assert expense_count(db) == 0


def test_add_expense_raises_graphql_error_for_unknown_category(client, db, food):
    body = run(client, ADD, valid_input(food, categoryId=999))

    assert body["data"] is None
    assert body["errors"][0]["message"] == "Category 999 does not exist"
    assert body["errors"][0]["extensions"] == {"code": "BAD_USER_INPUT"}
    assert expense_count(db) == 0


@pytest.mark.parametrize(
    "overrides",
    [{"spentOn": "2026-02-30"}, {"spentOn": "yesterday"}, {"amount": "abc"}, {"categoryId": None}],
    ids=["impossible date", "not a date", "amount not a number", "null category"],
)
def test_add_expense_rejects_values_of_the_wrong_type(client, db, food, overrides):
    body = run(client, ADD, valid_input(food, **overrides))

    assert body["data"] is None
    assert "errors" in body
    assert expense_count(db) == 0


def test_add_expense_rejects_input_with_a_missing_field(client, db, food):
    variables = valid_input(food)
    del variables["input"]["description"]

    body = run(client, ADD, variables)

    assert body["data"] is None
    assert "description" in body["errors"][0]["message"]
    assert expense_count(db) == 0


# deleteExpense


def test_delete_expense_returns_success_and_removes_it(client, db, food):
    db.add_all(
        Expense(category=food, amount=Decimal("5.00"), description=d, spent_on=date(2026, 11, 1))
        for d in ("Keep", "Remove")
    )
    db.commit()

    body = run(client, DELETE, {"id": 2})

    assert body == {"data": {"deleteExpense": {"success": True}}}
    assert db.get(Expense, 2) is None
    assert db.get(Expense, 1).description == "Keep"


def test_delete_expense_raises_graphql_error_for_missing_id(client, db, food):
    body = run(client, DELETE, {"id": 999})

    assert body["data"] is None
    assert len(body["errors"]) == 1
    error = body["errors"][0]
    assert error["message"] == "Expense 999 not found"
    assert error["extensions"] == {"code": "NOT_FOUND"}
    assert error["path"] == ["deleteExpense"]


def test_delete_expense_twice_fails_the_second_time(client, db, food):
    run(client, ADD, valid_input(food))

    first = run(client, DELETE, {"id": 1})
    second = run(client, DELETE, {"id": 1})

    assert first["data"]["deleteExpense"]["success"] is True
    assert second["data"] is None
    assert second["errors"][0]["message"] == "Expense 1 not found"


def test_schema_declares_the_mutations(client):
    body = run(
        client,
        """
        {
          __schema { mutationType { fields { name args { name type { kind name ofType { name } } } } } }
          __type(name: "AddExpenseInput") { kind inputFields { name } }
        }
        """,
    )

    fields = {f["name"]: f for f in body["data"]["__schema"]["mutationType"]["fields"]}
    assert set(fields) == {"addExpense", "deleteExpense"}
    assert fields["addExpense"]["args"][0]["name"] == "input"
    assert fields["addExpense"]["args"][0]["type"]["ofType"]["name"] == "AddExpenseInput"
    assert fields["deleteExpense"]["args"][0]["name"] == "id"
    assert body["data"]["__type"]["kind"] == "INPUT_OBJECT"
    assert {f["name"] for f in body["data"]["__type"]["inputFields"]} == {
        "amount",
        "description",
        "spentOn",
        "categoryId",
    }
