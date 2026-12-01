"""Initial schema: every table the app uses, as it is at this release.

Earlier migration history was merged into this file, so a database is created in one step.
Revision ID: 0001
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# Created in dependency order. Money is stored as exact TEXT (see app/money.py DecimalText).
STATEMENTS = [
    "CREATE TABLE accounts (\n\tid INTEGER NOT NULL, \n\tportfolio_id INTEGER NOT NULL, \n\tname VARCHAR(120) NOT NULL, \n\ttype VARCHAR(30) NOT NULL, \n\tinstitution VARCHAR(120), \n\tbase_currency VARCHAR(3) NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(portfolio_id) REFERENCES portfolios (id)\n)",
    "CREATE TABLE app_settings (\n\t\"key\" VARCHAR(50) NOT NULL, \n\tvalue TEXT NOT NULL, \n\tPRIMARY KEY (\"key\")\n)",
    "CREATE TABLE audit_log (\n\tid INTEGER NOT NULL, \n\tportfolio_id INTEGER, \n\tentity VARCHAR(30) NOT NULL, \n\tentity_id INTEGER, \n\taction VARCHAR(20) NOT NULL, \n\tbefore_json TEXT, \n\tafter_json TEXT, \n\tundone BOOLEAN NOT NULL, \n\tat DATETIME NOT NULL, \n\tPRIMARY KEY (id)\n)",
    "CREATE TABLE decisions (\n\tid INTEGER NOT NULL, \n\tportfolio_id INTEGER NOT NULL, \n\tdate DATE NOT NULL, \n\tsymbol VARCHAR(12) NOT NULL, \n\tdecision VARCHAR(4) NOT NULL, \n\treasoning TEXT NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(portfolio_id) REFERENCES portfolios (id)\n)",
    "CREATE TABLE fx_rates (\n\tid INTEGER NOT NULL, \n\tpair VARCHAR(6) NOT NULL, \n\tdate DATE NOT NULL, \n\trate VARCHAR NOT NULL, \n\tsource VARCHAR(20) NOT NULL, \n\tPRIMARY KEY (id)\n)",
    "CREATE TABLE holdings (\n\tid INTEGER NOT NULL, \n\tportfolio_id INTEGER NOT NULL, \n\tsymbol VARCHAR(12) NOT NULL, \n\tquantity VARCHAR NOT NULL, \n\tavg_cost VARCHAR NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(portfolio_id) REFERENCES portfolios (id)\n)",
    "CREATE TABLE ledger_transactions (\n\tid INTEGER NOT NULL, \n\tportfolio_id INTEGER NOT NULL, \n\taccount_id INTEGER NOT NULL, \n\tto_account_id INTEGER, \n\ttype VARCHAR(20) NOT NULL, \n\tdate DATE NOT NULL, \n\tseq INTEGER NOT NULL, \n\tsymbol VARCHAR(12), \n\tcurrency VARCHAR(3) NOT NULL, \n\tquantity VARCHAR, \n\tprice VARCHAR, \n\tfee VARCHAR NOT NULL, \n\tamount VARCHAR, \n\tamount2 VARCHAR, \n\tcurrency2 VARCHAR(3), \n\tratio VARCHAR, \n\tnotes TEXT, \n\tdeleted BOOLEAN NOT NULL, \n\trevision INTEGER NOT NULL, \n\tfx_rate VARCHAR, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(portfolio_id) REFERENCES portfolios (id), \n\tFOREIGN KEY(account_id) REFERENCES accounts (id), \n\tFOREIGN KEY(to_account_id) REFERENCES accounts (id)\n)",
    "CREATE TABLE portfolios (\n\tid INTEGER NOT NULL, \n\tname VARCHAR(120) NOT NULL, \n\tkind VARCHAR(12) NOT NULL, \n\tstarting_cash VARCHAR NOT NULL, \n\tcash VARCHAR NOT NULL, \n\tstart_date DATE NOT NULL, \n\tend_date DATE, \n\t\"current_date\" DATE NOT NULL, \n\tposition_pct VARCHAR NOT NULL, \n\tuniverse TEXT NOT NULL, \n\tstatus VARCHAR(20) NOT NULL, \n\tlast_error TEXT, \n\tstrategy VARCHAR(60) NOT NULL, \n\ttrigger_json TEXT NOT NULL, \n\tparent_id INTEGER, \n\tforked_on DATE, \n\tchanged TEXT, \n\tis_demo BOOLEAN NOT NULL, \n\tprice_refresh VARCHAR(20) NOT NULL, \n\tPRIMARY KEY (id)\n)",
    "CREATE TABLE snapshots (\n\tid INTEGER NOT NULL, \n\tportfolio_id INTEGER NOT NULL, \n\tdate DATE NOT NULL, \n\tcash VARCHAR NOT NULL, \n\tholdings_value VARCHAR NOT NULL, \n\ttotal_value VARCHAR NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(portfolio_id) REFERENCES portfolios (id)\n)",
    "CREATE TABLE symbol_quotes (\n\tid INTEGER NOT NULL, \n\tsymbol VARCHAR(12) NOT NULL, \n\tas_of DATETIME NOT NULL, \n\tclose VARCHAR NOT NULL, \n\tPRIMARY KEY (id)\n)",
    "CREATE TABLE trades (\n\tid INTEGER NOT NULL, \n\tportfolio_id INTEGER NOT NULL, \n\tdate DATE NOT NULL, \n\tsymbol VARCHAR(12) NOT NULL, \n\tside VARCHAR(4) NOT NULL, \n\tquantity VARCHAR NOT NULL, \n\tprice VARCHAR NOT NULL, \n\tamount VARCHAR NOT NULL, \n\treason TEXT NOT NULL, \n\tsource VARCHAR(12) NOT NULL, \n\tfee VARCHAR NOT NULL, \n\trealized_pnl VARCHAR NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(portfolio_id) REFERENCES portfolios (id)\n)",
    "CREATE TABLE watchlist (\n\tid INTEGER NOT NULL, \n\tsymbol VARCHAR(12) NOT NULL, \n\tadded_on DATE, \n\tPRIMARY KEY (id), \n\tUNIQUE (symbol)\n)",
    "CREATE INDEX ix_accounts_portfolio_id ON accounts (portfolio_id)",
    "CREATE INDEX ix_decisions_portfolio_id ON decisions (portfolio_id)",
    "CREATE INDEX ix_holdings_portfolio_id ON holdings (portfolio_id)",
    "CREATE INDEX ix_ledger_transactions_portfolio_id ON ledger_transactions (portfolio_id)",
    "CREATE INDEX ix_portfolios_parent_id ON portfolios (parent_id)",
    "CREATE INDEX ix_snapshots_portfolio_id ON snapshots (portfolio_id)",
    "CREATE INDEX ix_symbol_quotes_as_of ON symbol_quotes (as_of)",
    "CREATE INDEX ix_symbol_quotes_symbol ON symbol_quotes (symbol)",
    "CREATE INDEX ix_trades_portfolio_id ON trades (portfolio_id)",
]


def upgrade() -> None:
    for statement in STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    for name in (
        "symbol_quotes", "snapshots", "trades", "watchlist", "ledger_transactions", "holdings", "decisions",
        "audit_log", "accounts", "fx_rates", "app_settings", "portfolios",
    ):
        op.execute(f"DROP TABLE IF EXISTS {name}")
