import duckdb
import os
RAIZ = "/mnt/disco2/projects/kyc/proyecto_kyc"
padron_path = os.path.join(RAIZ, "bases", "padron.duckdb")
con = duckdb.connect(padron_path, read_only=True)
# Search for Garcia Soto at Cerro del Cubilete 56
query = """
SELECT * FROM padron 
WHERE LOWER(CONCAT_WS(' ', CALLE, NUM_EXT, NUM_INT)) LIKE '%cerro del cubilete 56%'
AND (UPPER(PATERNO) LIKE '%GARCIA%' OR UPPER(MATERNO) LIKE '%GARCIA%' OR UPPER(NOMBRE) LIKE '%GARCIA%')
"""
try:
    result = con.execute(query).fetchall()
    print(f"Found {len(result)} Garcia Soto at Cerro del Cubilete 56:")
    for row in result:
        print(row)
except Exception as e:
    print(f"Error: {e}")
finally:
    con.close()
