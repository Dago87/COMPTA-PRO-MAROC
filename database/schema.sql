PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS companies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_name TEXT NOT NULL,
    legal_form TEXT NOT NULL,
    ice TEXT,
    tax_identifier TEXT,
    commercial_register TEXT,
    professional_tax TEXT,
    address TEXT,
    city TEXT,
    fiscal_year_start TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_companies_active_name
    ON companies (is_active, company_name COLLATE NOCASE);

CREATE TRIGGER IF NOT EXISTS prevent_company_dossier_deletion
BEFORE DELETE ON companies
FOR EACH ROW
BEGIN
    SELECT RAISE(ABORT, 'Accounting dossiers cannot be deleted');
END;

CREATE TABLE IF NOT EXISTS administrator (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    username TEXT NOT NULL UNIQUE CHECK (username = 'comptable'),
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS backup_settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    external_directory TEXT,
    local_retention INTEGER NOT NULL DEFAULT 30 CHECK (local_retention BETWEEN 1 AND 365),
    external_retention INTEGER NOT NULL DEFAULT 12 CHECK (external_retention BETWEEN 1 AND 120)
);

INSERT OR IGNORE INTO backup_settings (id, external_directory, local_retention, external_retention)
VALUES (1, NULL, 30, 12);

CREATE TABLE IF NOT EXISTS backup_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    location TEXT NOT NULL CHECK (location IN ('local', 'external')),
    file_name TEXT,
    status TEXT NOT NULL CHECK (status IN ('success', 'failure')),
    size_bytes INTEGER,
    verified INTEGER NOT NULL DEFAULT 0 CHECK (verified IN (0, 1)),
    message TEXT
);

CREATE INDEX IF NOT EXISTS idx_backup_events_created_at
    ON backup_events (created_at DESC, id DESC);
