"""MCP server: the only component that can read employee records.

Who is asking arrives in the X-Actor-Id header, set by the app from the signed-in session.
It is not a tool argument, so the language model can neither see it nor change it.
Every tool checks access here, in code, whatever the model was talked into asking for.
"""

import hmac
import logging
from typing import Literal

import psycopg
from mcp.server.fastmcp import Context, FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from psycopg.rows import dict_row

from . import monday
from .config import settings
from .guardrails import redact

log = logging.getLogger("helpdesk.mcp")
mcp = FastMCP(
    "helpdesk-records", host=settings.mcp_host, port=settings.mcp_port, stateless_http=True
)

# Which access levels may see other people's records, by area. Managers see their reports.
STAFF_ACCESS = {"people": {"hr"}, "it": {"it"}}
# Same wording whether the person exists or not, so IDs cannot be probed.
DENIED = "Access denied: you can only view your own records, or those of people you are responsible for."


async def _query(sql: str, *params) -> list[dict]:
    async with await psycopg.AsyncConnection.connect(
        settings.mcp_database_url, row_factory=dict_row
    ) as conn:
        cursor = await conn.execute(sql, params)
        return await cursor.fetchall()


async def _actor(ctx: Context) -> dict:
    headers = ctx.request_context.request.headers
    expected = f"Bearer {settings.mcp_service_token}"
    if not settings.mcp_service_token or not hmac.compare_digest(
        headers.get("authorization", "").encode(), expected.encode()
    ):
        raise ToolError("Unauthorised client.")
    rows = await _query(
        "SELECT id, access_level FROM employees WHERE id = %s", headers.get("x-actor-id", "")
    )
    if not rows:
        raise ToolError("Unknown signed-in user.")
    return rows[0]


async def _authorise(ctx: Context, employee_id: str, area: str) -> str:
    actor = await _actor(ctx)
    employee_id = employee_id.strip().upper()
    if employee_id == actor["id"]:
        return employee_id
    target = await _query("SELECT manager_id FROM employees WHERE id = %s", employee_id)
    if target and (
        target[0]["manager_id"] == actor["id"] or actor["access_level"] in STAFF_ACCESS[area]
    ):
        return employee_id
    log.warning("denied actor=%s area=%s", actor["id"], area)
    raise ToolError(DENIED)


@mcp.tool()
async def get_employee_profile(employee_id: str, ctx: Context) -> dict:
    """Job title, department, manager, location, joining date and contact details of an employee.
    employee_id looks like E102."""
    employee_id = await _authorise(ctx, employee_id, "people")
    rows = await _query(
        """SELECT id, name, job_title, department, manager_id, location,
                  joined_on::text, email, phone FROM employees WHERE id = %s""",
        employee_id,
    )
    return rows[0]


@mcp.tool()
async def get_leave_balance(employee_id: str, ctx: Context) -> dict:
    """Leave days entitled, used and remaining for each leave type, plus the total remaining.
    employee_id looks like E102."""
    employee_id = await _authorise(ctx, employee_id, "people")
    rows = await _query(
        """SELECT leave_type, entitled::float, used::float, (entitled - used)::float AS remaining
           FROM leave_balances WHERE employee_id = %s ORDER BY leave_type""",
        employee_id,
    )
    return {
        "employee_id": employee_id,
        "balances": rows,
        "total_remaining": sum(r["remaining"] for r in rows),
    }


@mcp.tool()
async def get_leave_requests(employee_id: str, ctx: Context) -> dict:
    """Leave requests of an employee with dates and approval status. employee_id looks like E102."""
    employee_id = await _authorise(ctx, employee_id, "people")
    rows = await _query(
        """SELECT leave_type, start_date::text, end_date::text, status FROM leave_requests
           WHERE employee_id = %s ORDER BY start_date DESC LIMIT 20""",
        employee_id,
    )
    return {"employee_id": employee_id, "requests": rows}


@mcp.tool()
async def get_assigned_assets(employee_id: str, ctx: Context) -> dict:
    """Laptops and other IT equipment assigned to an employee, with issue date, age in years and warranty.
    employee_id looks like E102."""
    employee_id = await _authorise(ctx, employee_id, "it")
    rows = await _query(
        """SELECT tag, kind, model, issued_on::text, warranty_until::text,
                  round((current_date - issued_on) / 365.25, 1)::float AS age_years,
                  warranty_until < current_date AS out_of_warranty
           FROM assets WHERE employee_id = %s ORDER BY tag""",
        employee_id,
    )
    return {"employee_id": employee_id, "assets": rows}


@mcp.tool()
async def list_my_tickets(ctx: Context) -> dict:
    """The signed-in employee's own HR and IT tickets."""
    actor = await _actor(ctx)
    rows = await _query(
        """SELECT id, category, priority, summary, status, external_ref FROM tickets
           WHERE employee_id = %s ORDER BY id DESC LIMIT 20""",
        actor["id"],
    )
    return {"tickets": rows}


@mcp.tool()
async def create_ticket(
    category: Literal["HR", "IT"],
    priority: Literal["low", "medium", "high"],
    summary: str,
    ctx: Context,
) -> dict:
    """Raise a helpdesk ticket for the signed-in employee. Call it only when the employee asked
    for a ticket or agreed to one. summary: one or two sentences a support agent can act on."""
    actor = await _actor(ctx)
    summary = redact(summary.strip())[0][:500]
    if not summary:
        raise ToolError("The ticket needs a summary.")
    row = (
        await _query(
            """INSERT INTO tickets (employee_id, category, priority, summary)
               VALUES (%s, %s, %s, %s) RETURNING id, status""",
            actor["id"], category, priority, summary,
        )
    )[0]
    try:
        ref = await monday.create_item(f"[{category}/{priority}] {summary}")
        if ref:
            await _query(
                "UPDATE tickets SET external_ref = %s WHERE id = %s RETURNING id", ref, row["id"]
            )
    except Exception:  # The ticket exists locally; a board outage must not lose it.
        log.exception("monday.com sync failed for ticket %s", row["id"])
        ref = None
    return {"ticket_id": row["id"], "status": row["status"], "priority": priority, "external_ref": ref}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    mcp.run(transport="streamable-http")
