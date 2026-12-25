import psycopg2
from psycopg2 import sql, extras


class Database:

    def __init__(self):
        self.host = "127.0.0.1"
        self.database = "ibg_naruto"
        self.user = "postgres"
        self.password = "Nmnv@12021976"
        self.port = 5432
        self.connection = None
        self.cursor = None

    def connect(self):
        try:
            self.connection = psycopg2.connect(
                host=self.host,
                database=self.database,
                user=self.user,
                password=self.password,
                port=self.port
            )
            self.cursor = self.connection.cursor(cursor_factory=extras.DictCursor)
            print("Database connection established.")
        except psycopg2.Error as e:
            print(f"Error connecting to database: {e}")

    def close(self):
        if self.cursor:
            self.cursor.close()
        if self.connection:
            self.connection.close()
        print("Database connection closed.")

    def execute_query(self, query, params=None):
        """Execute a query (SELECT, INSERT, UPDATE, DELETE)"""
        try:
            self.cursor.execute(query, params)
            if query.strip().upper().startswith("SELECT"):
                return self.cursor.fetchall()  # Return results for SELECT
            else:
                self.connection.commit()  # Commit for INSERT, UPDATE, DELETE
                return self.cursor.rowcount  # Return affected rows count
        except psycopg2.Error as e:
            self.connection.rollback()
            print(f"Error executing query: {e}")
            raise e

    def execute_stored_procedure(self, proc_name, params=None):
        """Execute a stored procedure with optional parameters"""
        if not self.cursor or not self.connection:
            print("Database connection not established")
            return False
        try:
            # Construct the CALL statement with the appropriate number of parameters
            placeholders = ','.join(['%s'] * len(params)) if params else ''
            call_statement = f"CALL {proc_name}({placeholders})"
            
            # Execute the procedure using execute() instead of callproc()
            self.cursor.execute(call_statement, params)
            self.connection.commit()
            print(f"Successfully executed procedure {proc_name}")
            return True
                
        except psycopg2.Error as e:
            self.connection.rollback()
            print(f"Error executing stored procedure '{proc_name}': {str(e)}")
            raise e
            
        except Exception as e:
            self.connection.rollback()
            print(f"Unexpected error in procedure '{proc_name}': {str(e)}")
            raise e
    
    def refresh_materialized_view(self, mv_name):
        try:
            self.cursor.execute(
                sql.SQL("REFRESH MATERIALIZED VIEW {}").format(
                    sql.Identifier(mv_name)
                )
            )
            self.connection.commit()
            print(f"[INFO] Materialized view refreshed with data: {mv_name}")
            return True

        except psycopg2.Error as e:
            self.connection.rollback()
            print(f"[ERROR] Failed to refresh materialized view {mv_name}: {e}")
            raise e
       
    def execute_many(self, query, params_list):
        """Execute a batch of commands with different parameters"""
        try:
            extras.execute_batch(self.cursor, query, params_list)
            self.connection.commit()
            return self.cursor.rowcount
        except psycopg2.Error as e:
            self.connection.rollback()
            print(f"Error executing batch query: {e}")
            raise e

    def begin_transaction(self):
        """Explicitly begin a transaction"""
        if self.connection:
            self.connection.autocommit = False

    def commit_transaction(self):
        """Commit the current transaction"""
        if self.connection:
            self.connection.commit()
            self.connection.autocommit = True

    def rollback_transaction(self):
        """Rollback the current transaction"""
        if self.connection:
            self.connection.rollback()
            self.connection.autocommit = True

