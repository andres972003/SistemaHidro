import math

class Aerogenerador:
    def __init__(self, R, B):
        """
        :param R: Radio del aerogenerador (m)
        :param B: Angulo de Pitch
        """
        self.R = R
        self.B = B

    def calcular_torque(self, Wr, Ws):
        # Modelo aerodinámico con coeficientes
        c1 = 0.5176
        c2 = 116
        c3 = 0.4
        c4 = 5
        c5 = 21
        c6 = 0.0068

        # Validación y ajuste de valores de velocidad
        ws = max(1e-6, min(Ws, 1e6))
        wr = max(1e-6, min(Wr, 1e6))

        # Cálculo del factor de velocidad específica (lambda1)
        lambda1 = (self.R * wr) / ws
        x = 1 / (1/(lambda1 + 0.08 * self.B) - 0.035/(self.B**3 + 1))
        
        # Cálculo del coeficiente de potencia (cp)
        cp = c1 * (c2/x - c3*self.B - c4) * math.exp(-c5/x) + c6 * lambda1
        
        # Cálculo de la potencia mecánica (pm)
        pm = self.R * 1.88496 * (ws**3) * cp

        # Retorno del torque
        return -(pm / wr)

        