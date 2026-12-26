-- Least privilege: the web app cannot read employee records at all. Only the MCP
-- server can, and even it can only add tickets, never edit people or leave.
CREATE ROLE helpdesk_app LOGIN;
CREATE ROLE helpdesk_mcp LOGIN;

GRANT SELECT, INSERT, DELETE ON policy_chunks TO helpdesk_app;
GRANT INSERT ON audit_log TO helpdesk_app;
GRANT USAGE ON SEQUENCE audit_log_id_seq TO helpdesk_app;

GRANT SELECT ON employees, leave_balances, leave_requests, assets, tickets TO helpdesk_mcp;
GRANT INSERT ON tickets TO helpdesk_mcp;
GRANT UPDATE (external_ref) ON tickets TO helpdesk_mcp;
GRANT USAGE ON SEQUENCE tickets_id_seq TO helpdesk_mcp;
