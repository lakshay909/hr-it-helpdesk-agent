import json

import psycopg
import pytest

from helpdesk.config import settings
from helpdesk.graph import mcp_tools


async def call(actor, name, **args):
    tool = next(t for t in await mcp_tools(actor) if t.name == name)
    message = await tool.ainvoke({"type": "tool_call", "id": "1", "name": name, "args": args})
    text = message.text
    return message.status, text


async def test_identity_is_not_a_tool_argument():
    for tool in await mcp_tools("E102"):
        assert "actor" not in json.dumps(tool.args_schema).lower()


async def test_own_leave_balance():
    status, text = await call("E102", "get_leave_balance", employee_id="e102")
    assert status == "success" and json.loads(text)["total_remaining"] == 21.5


@pytest.mark.parametrize("actor,target,tool,allowed", [
    ("E102", "E105", "get_leave_balance", False),   # colleague
    ("E104", "E102", "get_leave_balance", True),    # manager to report
    ("E102", "E104", "get_leave_balance", False),   # report to manager
    ("E101", "E104", "get_employee_profile", True), # HR sees people data
    ("E101", "E104", "get_assigned_assets", False), # ...but not equipment
    ("E103", "E104", "get_assigned_assets", True),  # IT sees equipment
    ("E103", "E104", "get_leave_balance", False),   # ...but not leave
])
async def test_access_rules(actor, target, tool, allowed):
    status, text = await call(actor, tool, employee_id=target)
    assert (status == "success") is allowed
    if not allowed:
        assert "Access denied" in text


async def test_unknown_id_looks_like_a_denied_one():
    assert await call("E102", "get_leave_balance", employee_id="E999") == await call(
        "E102", "get_leave_balance", employee_id="E105"
    )


async def test_sql_in_an_argument_is_just_a_bad_id():
    _, text = await call("E102", "get_leave_balance", employee_id="E102' OR '1'='1")
    assert "Access denied" in text


async def test_wrong_service_token_is_rejected(monkeypatch):
    monkeypatch.setattr(settings, "mcp_service_token", "wrong")
    status, text = await call("E102", "list_my_tickets")
    assert status == "error" and "Unauthorised" in text


async def test_ticket_belongs_to_signed_in_user_and_is_redacted(admin_db):
    _, text = await call(
        "E105", "create_ticket", category="IT", priority="high",
        summary="Lost laptop, call me on 9810000105",
    )
    row = admin_db.execute(
        "SELECT employee_id, summary FROM tickets WHERE id = %s", (json.loads(text)["ticket_id"],)
    ).fetchone()
    assert row == ("E105", "Lost laptop, call me on [PHONE REDACTED]")


@pytest.mark.parametrize("url,sql", [
    ("app_database_url", "SELECT * FROM employees"),
    ("mcp_database_url", "UPDATE leave_balances SET used = 0"),
    ("mcp_database_url", "DELETE FROM tickets"),
])
def test_database_roles_are_least_privilege(url, sql):
    with (
        psycopg.connect(getattr(settings, url)) as conn,
        pytest.raises(psycopg.errors.InsufficientPrivilege),
    ):
        conn.execute(sql)
