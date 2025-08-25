import pandas as pd
import json
import time
import csv

from Aerogenerador import Aerogenerador
from PMSG import SistemaPMG
from Rectificador import Rectificador
from Transformadas import Transformadas
from RedTrifasica import RedTrifasica
from GridInverter import GridConnectedInverter
#from GraficadorEolico import graficar_resultados
from mqtt import MQTTClient


class SistemaHidro:
    def __init__(self):
        # Instanciar módulos
        self.aerogenerador = Aerogenerador(R=2.5, B=8.0)
        self.sistema_pmg = SistemaPMG(relacion_transmision=4)
        self.rectificador = Rectificador()
        self.redtrifasica = RedTrifasica()
        self.transformadas = Transformadas()
        self.inversor = GridConnectedInverter()
        self.datos = []
        self.sample_time = 0.001
        self.mqtt_client = MQTTClient(client_id="",username="",password="",host="192.168.0.13",port=1883)
        
        # Contexto global compartido
        self.contexto = {
            "Duracion":0.0,
            "time": 0.0,
            "Wr": 0.0,
            "Ws": 1.0,
            "Idi": 0.0,
            "Iq": 0.0,
            "Vqi": 0.0,
            "theta0": 0.0,
            "Vdi": 0.0,
            "Fsys": 0.0,
            "Vq": 0.0,   
            "Te": 0.0,
            "Tg": 0.0,
            "Tm": 0.0,
            "Wg": 0.0,
            "Vdc": 300.0,
            "Pdc_in": 0.0,
            "Pdc_out": 0.0,
            "Vdt": 0.0, 
            "pos":0
        }

    #def ejecutar(self, tiempo_simulacion=60):
    def ejecutar(self, tiempo_simulacion=240):

        ctx = self.contexto
        
        self.mqtt_client.connect("192.168.0.13", 1883)
        self.mqtt_client.loop_start()
        time.sleep(1)
        print("estado: conectado")
        
        self.mqtt_client.subscribe("n8n/server")
        self.mqtt_client.subscribe("n8n/recurso")
        #self.mqtt_client.subscribe("Red/Vabc")
        time.sleep(1)
        print("estado: suscrito")

        df = pd.read_excel('Hydro.xlsx', sheet_name=0)
        num_rows = len(df)
        print(num_rows)
        print("estado: inicio de simulación")

        while ctx["time"] < tiempo_simulacion:
            try:
                start = time.time()

                current_index = int(ctx["pos"])
                current_row = df.iloc[current_index]
                if current_index >= len(df):
                    print("Fin de datos de viento. Terminando simulación.")
                    break  # o return

                          # APLICA LA CORRECCIÓN AQUÍ
                ctx["Ws"] = round(current_row['Ws'] * 10, 2)

                if self.mqtt_client.result.get("hydro") == 1:

                    # Modelo aerodinámico
                    Tm = self.aerogenerador.calcular_torque(ctx["Wr"], ctx["Ws"])
                    ctx["Tm"] = Tm

                    # PMSM y Gearbox
                    datos_pmg = self.sistema_pmg.calcular_sistema(ctx["Vq"], ctx["Tm"], self.sample_time)
                    ctx["Iq"] = datos_pmg["Iq"]
                    ctx["Wg"] = datos_pmg["Wg"]
                    ctx["Te"] = datos_pmg["Te"]
                    ctx["Tg"] = datos_pmg["Tg"]
                    ctx["Wr"] = datos_pmg["Wr"]

                    # Rectificador eólico
                    Vdc, Vq, Pdc_in, Pdc_out = self.rectificador.ejecutar(ctx["Ws"], ctx["Wr"], ctx["Iq"], ctx["Idi"], ctx["Wg"],ctx["Vdc"], self.sample_time)
                    ctx["Vdc"] = Vdc
                    ctx["Vq"] = Vq
                    ctx["Pdc_in"] = Pdc_in
                    ctx["Pdc_out"] = Pdc_out

                    # Inversor conectado a red
                    Pw, Pq, Idi, Iqi, Vdt, Idiref = self.inversor.step(ctx["Vdc"], ctx["Vdi"], ctx["Vqi"], ctx["theta0"], ctx["Iq"],self.sample_time)
                    ctx["Idi"] = Idi
                    ctx["Iqi"] = Iqi
                    ctx["Vdt"] = Vdt

                    # Actualiza la dinámica de la red
                    Va, Vb, Vc = self.redtrifasica.step(ctx["time"], Pw, Pq)

                    # Esperar hasta recibir datos de red -  Actualiza la dinámica de la red MQTT
                    # while not self.mqtt_client.red:
                        #time.sleep(0.1)
                    # Va = self.mqtt_client.red.get("Va")
                    # Vb = self.mqtt_client.red.get("Vb")
                    # Vc = self.mqtt_client.red.get("Vc")

                    # Transformadas
                    Valpha, Vbeta, theta0, Vqi, Vdi, Fsys = self.transformadas.aplicar_transformadas([Va, Vb, Vc], ctx["Vqi"])
                    ctx["theta0"] = theta0 
                    ctx["Vqi"] = Vqi
                    ctx["Vdi"] = Vdi
                    ctx["Fsys"] = Fsys 

                    # Actualizar tiempo
                    ctx["time"] = round(ctx["time"] + self.sample_time, 3)
                    ctx["Duracion"] = (time.time() - start) + ctx["Duracion"] 
                    lectura = self.mqtt_client.recurso.get("recurso")
                    
                    self.datos.append([
                        ctx["time"], ctx["Wr"], ctx["Tm"],  ctx["Wg"], ctx["Tg"],
                                    ctx["Iq"],  ctx["Vdc"], ctx["Pdc_in"],
                                    ctx["Idi"], Idiref,     Pdc_out,
                                    Pw,         Pq,         ctx["Ws"]/10])
                    
                    if ctx["Duracion"] >= 5 and lectura == 1:
                    

                        ctx["Duracion"] = 0.0   
                        lectura = 0 
                        ctx["pos"] += 1

                        payload_completo = {
                            "timestamp": time.time(),
                            "estado": "online",
                            
                            "activa_Pw": Pw/1000,
                            "reactiva_Pq": Pq/1000,
                            
                            "entrada_Pdc_in": Pdc_in,
                            "salida_Pdc_out": Pdc_out,
                            
                            "velocidad_rotor_Wr": ctx["Wr"],
                            "velocidad_PMSG_Wg": ctx["Wg"],
                            "torque_mecanico_Tm": ctx["Tm"],
                            "torque_PMSG_Tg": ctx["Tg"],
                            
                            "velocidad_agua_Ws": ctx["Ws"]/10,

                            "d_ref_Idiref": Idiref,
                            "d_Id": ctx["Idi"],
                            "q_Iq": ctx["Iqi"],
                        
                            "voltaje_dc": ctx["Vdc"]
                        }
                        #print("Enviando...")
                        payload_json_string = json.dumps(payload_completo, indent=4)
                        self.mqtt_client.publish("Generacion/hydro1/telemetria", payload_json_string)
                        print(f"Ws: {ctx['Ws']/10}, Pw: {Pw/1000}, -> Publicado")

                else:
                    print("Simulación en pausa. Esperando señal de arranque (hydro:1)...")
                    time.sleep(1) 
                
            except Exception as e:
                print(f"Error during simulation: {e}")
                break

        # Guardar CSV
        header = ["Tiempo", "Wr",     "Tm",     "Wg",       "Tg",
                            "Iq",     "Vdc",      "Pdc_in",
                            "Idi",    "Idiref",   "Pdc_out",
                             "Pw",     "Pq",    "Ws"]
        
        with open("resultadosHydro.csv", "w", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(header)
            writer.writerows(self.datos)

        self.mqtt_client.loop_stop()
    
        # Graficar resultados - Si activo esto la simulacion dura 39s si lo quito baja a 22s, para 20 s de
        # graficar_resultados()

if __name__ == "__main__":
    sistema = SistemaHidro()
    sistema.ejecutar()




