import pandas as pd

archivo = "yjmob100k-dataset1.csv"
chunksize = 500_000

def norm_col(nombre):
    return str(nombre).strip().lower().replace("-", "_").replace(" ", "_")

def detectar_columna_uid(path):
    muestra = pd.read_csv(path, nrows=5)
    columnas = {norm_col(c): c for c in muestra.columns}

    posibles = ["uid", "user_id", "userid", "user", "id", "user id"]

    for p in posibles:
        clave = norm_col(p)
        if clave in columnas:
            return True, columnas[clave]

    return False, 0


def calcular_uid_maximo(path):
    tiene_header, columna_uid = detectar_columna_uid(path)

    max_uid = None
    min_uid = None

    if tiene_header:
        lector = pd.read_csv(
            path,
            usecols=[columna_uid],
            chunksize=chunksize
        )

        for parte in lector:
            valores = pd.to_numeric(parte[columna_uid], errors="coerce").dropna()

            if len(valores) == 0:
                continue

            valor_max = valores.max()
            valor_min = valores.min()

            if max_uid is None or valor_max > max_uid:
                max_uid = valor_max

            if min_uid is None or valor_min < min_uid:
                min_uid = valor_min

    else:
        lector = pd.read_csv(
            path,
            header=None,
            usecols=[0],
            chunksize=chunksize
        )

        for parte in lector:
            valores = pd.to_numeric(parte[0], errors="coerce").dropna()

            if len(valores) == 0:
                continue

            valor_max = valores.max()
            valor_min = valores.min()

            if max_uid is None or valor_max > max_uid:
                max_uid = valor_max

            if min_uid is None or valor_min < min_uid:
                min_uid = valor_min

    return int(min_uid), int(max_uid)


print("Calculando uid mínimo y máximo...")

uid_min, uid_max = calcular_uid_maximo(archivo)

print("UID mínimo:", uid_min)
print("UID máximo:", uid_max)

if uid_max < 200_000:
    print("OK: el UID máximo es pequeño, como esperabas.")
else:
    print("ADVERTENCIA: el UID máximo parece grande. Revisa si estás leyendo la columna correcta.")