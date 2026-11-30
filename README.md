# csv-bank-categorizer

CLI en Python que lee un extracto bancario en CSV, categoriza cada movimiento con reglas que defines tú
en un archivo TOML y muestra un resumen mensual de gastos, ingresos y balance (en texto o JSON).

> Herramienta de análisis personal con datos de ejemplo ficticios. No realiza operaciones ni da consejos financieros.

## Problema que resuelve

Los bancos exportan movimientos con descripciones poco legibles (`SUPERMERCADO EJEMPLO 0123`).
Para saber en qué se va el dinero cada mes hay que clasificarlos a mano. Esta herramienta automatiza esa
clasificación con reglas simples, fáciles de editar y de versionar.

## Uso

Requiere Python 3.11 o superior y no tiene dependencias externas.

```powershell
pip install -e ".[dev]"      # opcional; también vale ejecutar con PYTHONPATH=src
csv-bank-categorizer examples/extracto.csv --rules examples/rules.toml
csv-bank-categorizer examples/extracto.csv --rules examples/rules.toml --format json
```

Sin instalar: `python -m csv_bank_categorizer examples/extracto.csv --rules examples/rules.toml` con `PYTHONPATH=src`.

### Formato del CSV

Cabecera obligatoria con las columnas `date`, `description` y `amount` (en cualquier orden, sin distinguir
mayúsculas). Importe negativo = gasto, positivo = ingreso.

Opciones para extractos de otros bancos: `--delimiter ";"`, `--date-format "%d/%m/%Y"`, `--decimal-sep ","`.

### Formato de las reglas

```toml
default_category = "Otros"

[[rules]]
category = "Supermercado"
keywords = ["supermercado"]
```

Una regla coincide si alguna de sus palabras clave aparece en la descripción (sin distinguir mayúsculas).
**Gana la primera regla que coincida**, por lo que el orden del archivo importa.

### Salida de ejemplo

```
== 2026-10 ==
  Vivienda                       650.00
  Supermercado                   132.42
  ...
  Total gastos                   892.91
  Ingresos                     1,800.00
  Balance                        907.09
```

## Decisiones técnicas

- **`Decimal` en vez de `float`** para los importes, para evitar errores de redondeo con dinero.
- **Reglas en TOML**: legible para una persona y se lee con `tomllib`, que ya viene en la biblioteca estándar
  desde Python 3.11, así que no hay dependencias.
- **Coincidencia por subcadena y primera regla gana**: simple de explicar y de depurar. Es una elección de
  simplicidad, no la única posible.
- **Separación en módulos** (`parser`, `rules`, `report`, `cli`) con funciones puras, de modo que cada parte
  se prueba por separado. Los modelos son `dataclass` inmutables.
- **Errores claros**: el CSV y las reglas se validan y el CLI devuelve código 2 con un mensaje, indicando la
  línea cuando el fallo está en un dato concreto.

## Tests

```powershell
pip install -e ".[dev]"
pytest
```

Cubren el parseo (formatos europeos, BOM, errores con número de línea), las reglas (prioridad, validación),
el resumen mensual y el CLI de extremo a extremo con los archivos de `examples/`.

## Limitaciones

- Solo coincidencia por subcadena: no hay expresiones regulares, ni reglas por importe o por fecha.
- Un único archivo CSV por ejecución y una sola moneda; no hay conversión de divisas.
- Sin detección de duplicados ni de transferencias entre cuentas propias (cuentan como gasto/ingreso).
- Los formatos reales de cada banco varían; aquí se asume la cabecera `date,description,amount`.
- Los datos de `examples/` son ficticios.
