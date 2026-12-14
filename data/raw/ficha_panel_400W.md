# Ficha técnica del panel solar (fase 3)

Panel: Placa Solar Fotovoltaica Eleksol 400W Monocristalina Full Black
Marca: Eleksol. Referencia del distribuidor: PSFM-ELEK400BLACK
Fuente: https://fusionenergiasolar.es/placas-solares-monocristalinas/2415-placa-solar-fotovoltaica-eleksol-400w-monocristalina-full-black.html
Fecha de consulta: 14/12/2026

## Datos del fabricante

| Parámetro | Valor |
|---|---|
| Potencia nominal (STC) | 400 W (tolerancia 0 a +5 W) |
| Tipo de célula | Monocristalina, 108 células |
| Eficiencia del módulo | 22,43 % |
| Peso | 18 kg |
| Dimensiones | 1708 × 1044 × 30 mm |
| Tensión máxima del sistema | 1000 V DC |
| Garantía de potencia | 25 años, al menos el 80 % de la potencia nominal al final |
| Precio | 198 € con IVA (14/12/2026) |

### Datos eléctricos: la web da dos versiones distintas

| Parámetro | Apartado "Ficha técnica" | Lista de especificaciones |
|---|---|---|
| VMPP | 36,10 V | 33,4 V |
| IMPP | 11,09 A | 11,68 A |
| VOC | 42,10 V | 39,29 V |
| ISC | 12,05 A | 12,87 A |

La primera versión da 400,3 W (36,10 × 11,09), que cuadra con los 400 W nominales. La segunda da 390,1 W (33,4 × 11,68), por debajo de la tolerancia de la ficha (0 a +5 W). Hay que confirmar con el PDF de la ficha del fabricante que enlaza la web. Para la simulación no afecta, porque solo usamos la potencia nominal y la superficie.

## Datos calculados por nosotros

| Parámetro | Cálculo | Valor |
|---|---|---|
| Superficie del panel | 1,708 m × 1,044 m | 1,78 m² |
| Eficiencia comprobada | 400 W / (1,78 m² × 1000 W/m²) | 22,4 % (cuadra con el 22,43 % de la ficha) |

## Cómo se usa en la simulación

- El CSV de PVWatts (`data/raw/pvwatts_hourly.csv`) ya está calculado para un sistema de 0,4 kW, es decir, para un panel de 400 W.
- Producción de un panel = producción del CSV, sin multiplicar por 0,4.
- Las pérdidas del sistema ya están en PVWatts (14,08 %), así que no se vuelven a aplicar.
- La superficie (1,78 m² por panel) sirve para comprobar que los paneles caben en la marquesina de la estación.
- El precio sirve si se compara el coste de las distintas combinaciones de paneles y batería.
