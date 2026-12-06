from app.integrations.erp import get_erp_connection

connection = None
cursor = None

try:
    connection = get_erp_connection()
    cursor = connection.cursor(as_dict=True)

    cursor.execute(
        """
        SELECT
            ORDINAL_POSITION,
            COLUMN_NAME,
            DATA_TYPE
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = 'dbo'
          AND TABLE_NAME = 'WH_RequisicionDetalle'
        ORDER BY ORDINAL_POSITION
        """
    )

    rows = cursor.fetchall()

    print()
    print("COLUMNAS DE WH_RequisicionDetalle")
    print("=" * 90)

    for row in rows:
        print(
            str(row["ORDINAL_POSITION"])
            + ". "
            + str(row["COLUMN_NAME"])
            + " | "
            + str(row["DATA_TYPE"])
        )

    print("=" * 90)
    print("Total de columnas:", len(rows))

finally:
    if cursor is not None:
        cursor.close()

    if connection is not None:
        connection.close()
