import pandas as pd

# Leer el archivo Excel
df = pd.read_excel('Wind.xlsx', sheet_name=0)

# Recorrer fila por fila
for index, row in df.iterrows():
    print(f"Fila {index}:") #Fila 0:
    datos = row.to_dict()
    #print(datos["Ws"])  # Convierte la fila a diccionario {'t': 0.0, 'Ws': 8.0}
