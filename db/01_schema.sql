CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE employees (
  id           text PRIMARY KEY CHECK (id ~ '^E[0-9]{3}$'),
  name         text NOT NULL,
  department   text NOT NULL,
  job_title    text NOT NULL,
  manager_id   text REFERENCES employees(id),
  access_level text NOT NULL DEFAULT 'employee' CHECK (access_level IN ('employee','hr','it')),
  email        text NOT NULL,
  phone        text NOT NULL,
  location     text NOT NULL,
  joined_on    date NOT NULL
);

CREATE TABLE leave_balances (
  employee_id text REFERENCES employees(id),
  leave_type  text CHECK (leave_type IN ('casual','sick','earned')),
  entitled    numeric(4,1) NOT NULL,
  used        numeric(4,1) NOT NULL CHECK (used >= 0 AND used <= entitled),
  PRIMARY KEY (employee_id, leave_type)
);

CREATE TABLE leave_requests (
  id          serial PRIMARY KEY,
  employee_id text NOT NULL REFERENCES employees(id),
  leave_type  text NOT NULL,
  start_date  date NOT NULL,
  end_date    date NOT NULL CHECK (end_date >= start_date),
  status      text NOT NULL CHECK (status IN ('pending','approved','rejected'))
);

CREATE TABLE assets (
  tag         text PRIMARY KEY,
  employee_id text NOT NULL REFERENCES employees(id),
  kind        text NOT NULL,
  model       text NOT NULL,
  issued_on   date NOT NULL,
  warranty_until date NOT NULL
);

CREATE TABLE tickets (
  id           serial PRIMARY KEY,
  employee_id  text NOT NULL REFERENCES employees(id),
  category     text NOT NULL CHECK (category IN ('HR','IT')),
  priority     text NOT NULL CHECK (priority IN ('low','medium','high')),
  summary      text NOT NULL,
  status       text NOT NULL DEFAULT 'open',
  external_ref text,
  created_at   timestamptz NOT NULL DEFAULT now()
);

-- 384 dimensions = BAAI/bge-small-en-v1.5
CREATE TABLE policy_chunks (
  id        text PRIMARY KEY,
  title     text NOT NULL,
  section   text NOT NULL,
  content   text NOT NULL,
  embedding vector(384) NOT NULL
);

-- Decisions only. Message text is deliberately never stored here.
CREATE TABLE audit_log (
  id         bigserial PRIMARY KEY,
  at         timestamptz NOT NULL DEFAULT now(),
  actor_id   text NOT NULL,
  channel    text NOT NULL,
  outcome    text NOT NULL,
  tools      text[] NOT NULL,
  redactions int NOT NULL,
  latency_ms int NOT NULL
);
