from typing import List, Dict
import os
import psycopg2
import sqlglot
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Initializes your MCP server instance. It's used to register your tools.
mcp = FastMCP("postgres-server")

# Database connection configuration from environment variables
DB_CONFIG = {
    "dbname": os.getenv("DB_NAME", "practice_db"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", "password123"),
    "host": os.getenv("DB_HOST", "localhost"),
    "port": os.getenv("DB_PORT", "5432"),
}

@mcp.tool()
async def execute_sql(sql_string: str) -> Dict:
    """Execute a SQL query and return the results. Returns a dict with key 'rows' containing the full list of row dicts."""
    # Parse the SQL query using sqlglot for syntax checking
    try:
        parsed = sqlglot.parse_one(sql_string)
    except Exception as e:
        return {"rows": [{"error": f"SQLGLOT Error parsing SQL: {e}"}]}
    try:
        with psycopg2.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute(sql_string)
                col_names = [desc[0] for desc in cur.description]
                raw_data = cur.fetchall()
                rows = [dict(zip(col_names, r)) for r in raw_data]
                return {"rows": rows}
    except Exception as e:
        return {"rows": [{"error": f"PSYCOPG2 Error executing SQL: {e}"}]}

@mcp.tool()
async def list_tables() -> List[str]:
    """Return the list of table names available in the current database."""
    sql = """
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public'
        order by table_name
    """
    with psycopg2.connect(**DB_CONFIG) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = [r[0] for r in cur.fetchall()]
    return rows

@mcp.tool()
async def get_schema(table: str) -> Dict:
    """Return column names and types for a given table. Returns a dict with key 'columns' 
    containing the full list of {column, type}."""
    sql = """
        SELECT column_name, data_type
        FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = %s
        ORDER BY ordinal_position
    """
    with psycopg2.connect(**DB_CONFIG) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (table,))
            rows = [{"column": r[0], "type": r[1]} for r in cur.fetchall()]
    return {"columns": rows}

@mcp.tool()
async def get_last_updated_timestamps(table: str) -> List[Dict]:
    """Returns the last updated timestamp for tables that have columns with a timestamp"""
    schema_result = await get_schema(table)
    schema = schema_result["columns"]
    # check if timestamp columns exist in the schema
    timestamp_columns = [row['column'] for row in schema if 'timestamp' in row['type'].lower()]
    if timestamp_columns:
        sql_max = [f'max({column}) as most_recent_{column}' for column in timestamp_columns]
        columns_for_query = ', '.join(col for col in sql_max)
        sql = f"""
            SELECT {columns_for_query}
            FROM {table}
        """
        result = await execute_sql(sql)
        return result["rows"]
    else:
        return [{'error': 'No timestamp columns available'}]

def main():
    # Run MCP server using stdio transport for AI assistant integration
    mcp.run(transport="stdio")

if __name__ == "__main__":
    main()
