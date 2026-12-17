# Estructuras Matemáticas Discretas

Formalización de las reglas de EcoRAEE Cloud y modelo de red con flujo máximo (RF-MD-01 a RF-MD-05).

| Archivo | Contenido |
|---|---|
| `flujo.py` | Edmonds-Karp (BFS), corte mínimo y armado de la red EcoRAEE desde la base |
| `test_flujo.py` | 5 pruebas: red manual, red de Cormen, conservación, red sin camino y escenarios |

```bash
python math/test_flujo.py
```

## 1. Lógica proposicional (RF-MD-01)

Cada regla se escribe como una implicación. La regla solo se rompe en la fila donde el antecedente es verdadero y el consecuente es falso: la base de datos o la API rechazan exactamente esa fila.

### R1 · Solo un técnico evalúa (RN-02)

`p`: el usuario registra una evaluación · `q`: el usuario tiene rol técnico · Regla: **p → q**

| p | q | p → q | Qué pasa |
|---|---|---|---|
| V | V | V | Se guarda la evaluación |
| V | F | **F** | Trigger `aplicar_evaluacion()` lanza error |
| F | V | V | No hay evaluación |
| F | F | V | No hay evaluación |

### R2 · Un equipo no recuperable no va a un beneficiario (RN-04)

`n`: clasificación = no recuperable · `b`: destino es beneficiario · Regla: **n → ¬b**

| n | b | ¬b | n → ¬b | Qué pasa |
|---|---|---|---|---|
| V | V | F | **F** | `destinos_posibles()` no ofrece ese destino; la API responde 400 |
| V | F | V | V | Puede ir a disposición o acopio |
| F | V | F | V | Reutilizable o reparable puede ir a la escuela |
| F | F | V | V | Otro destino permitido |

### R3 · La capacidad de la ruta no se supera (RN-05)

`t`: se autoriza una transferencia · `c`: peso ≤ capacidad disponible del mes · Regla: **t → c**

| t | c | t → c | Qué pasa |
|---|---|---|---|
| V | V | V | Se crea la transferencia |
| V | F | **F** | Trigger `validar_capacidad()`: «La ruta no tiene capacidad este mes» |
| F | V | V | — |
| F | F | V | — |

### R4 · Recibir exige ser del centro destino y subir evidencia (RN-03)

`r`: se confirma la llegada · `u`: el usuario pertenece al centro destino · `e`: hay evidencia · Regla: **r → (u ∧ e)**

| r | u | e | u ∧ e | r → (u ∧ e) |
|---|---|---|---|---|
| V | V | V | V | V |
| V | V | F | F | **F** |
| V | F | V | F | **F** |
| V | F | F | F | **F** |
| F | * | * | * | V |

Lo verifica la función `recibir_transferencia()` en `database/02_reglas.sql`.

### R5 · El cierre requiere destino final y evidencia (RN-08)

`z`: se cierra la trazabilidad · `f`: el estado es final (asignado, valorizado o en disposición) · `e`: hay evidencia de cierre · Regla: **z → (f ∧ e)**

La tabla es igual a la de R4. Las filas falsas las bloquean la tabla `transicion` (solo `{asignado, valorizado, en_disposicion} → cerrado`) y el endpoint `POST /api/dispositivos/{id}/cerrar`, que exige el archivo.

### R6 · Un equipo que vuelve a personas sale sin datos del donante (RN-09)

Regla nueva, salió de la matriz de riesgos de Innovación (`innovation/README.md` §3.1).

`p`: la clasificación es reutilizable o reparable · `q`: los datos se borraron o el equipo no tiene almacenamiento · Regla: **p → q**, equivalente a **¬p ∨ q**

| p | q | p → q | Qué pasa |
|---|---|---|---|
| V | V | V | Se guarda la evaluación |
| V | F | **F** | La API responde 400 y el CHECK `evaluacion_rn09_borrado` lo rechaza en la base |
| F | V | V | Se guarda (un equipo para reciclaje con el disco ya borrado) |
| F | F | V | Se guarda: el disco se destruye en la planta |

El CHECK de la base es literalmente la forma ¬p ∨ q: `clasificacion IN ('reciclable','no_recuperable') OR borrado_datos <> 'destruccion_en_planta'`.

## 2. Conjuntos, relaciones y funciones (RF-MD-02)

- **Roles** R = {admin, generador, operador, tecnico, coordinador, gestor, beneficiario}
- **Categorías** K = {computo, pantallas, telefonia, otros}
- **Clasificaciones** C = {reutilizable, reparable, reciclable, no_recuperable}
- **Estados** E = {registrado, recolectado, evaluado, en_reacondicionamiento, en_reciclaje, en_disposicion, asignado, valorizado, cerrado}
- **Relación de transición** T ⊆ E × E (tabla `transicion`, 11 pares):
  - registrado → recolectado → evaluado
  - evaluado → {en_reacondicionamiento, en_reciclaje, en_disposicion}
  - en_reacondicionamiento → {asignado, en_reciclaje}
  - en_reciclaje → valorizado
  - {asignado, valorizado, en_disposicion} → cerrado

  Propiedades de T:
  - **irreflexiva**: ningún (e, e) ∈ T
  - **antisimétrica**: no hay ciclos de longitud 2
  - **no transitiva**: registrado → recolectado → evaluado, pero (registrado, evaluado) ∉ T

  Su cierre transitivo T⁺ es un orden parcial estricto. Por eso un equipo nunca vuelve a un estado anterior.
- **Función de clasificación** κ: D → C es una función parcial. Solo está definida después de la evaluación (CHECK `estado IN ('registrado','recolectado') OR clasificacion IS NOT NULL`).
- **Función de destinos** δ: C → 𝒫(tipos de centro):
  - δ(reutilizable) = {beneficiario, reacondicionamiento, reciclaje, acopio}
  - δ(no_recuperable) = {disposicion, acopio}

  Está implementada en `DESTINOS` (`backend/trazabilidad/rutas.py`).

## 3. Grafo de la red (RF-MD-03)

G = (V, A, c) es un grafo dirigido con capacidad c: A → ℝ⁺ en kg/mes.

- V = 6 centros + fuente **S** + sumidero **T**
- S → cada centro de acopio, con capacidad igual a la del centro (800 y 600 kg)
- Cada centro que no es de acopio → T, con capacidad igual a la del centro
- 8 aristas reales tomadas de la tabla `arista`

```mermaid
flowchart LR
  S((S)) -->|800| AN[Acopio Norte]
  S -->|600| AS[Acopio Sur]
  AN -->|400| AS
  AN -->|150| TA[Taller Segunda Vida]
  AN -->|500| PR[Planta de Reciclaje]
  AS -->|100| TA
  AS -->|300| PR
  AS -->|200| CD[Celda de Disposición]
  TA -->|80| ES[Escuela Comunitaria Luz]
  TA -->|60| PR
  TA -->|300| T((T))
  PR -->|2000| T
  CD -->|1000| T
  ES -->|100| T
```

## 4. Algoritmo y resultados (RF-MD-04, RF-MD-05)

Edmonds-Karp busca caminos aumentantes con BFS: O(V·A²). Al terminar, los nodos alcanzables desde S en la red residual forman el lado S del **corte mínimo**. Las aristas que salen de ese conjunto están saturadas y son los cuellos de botella.

Los datos se leen de la vista `v_red` en RDS. El resultado se guarda en `resultado_flujo` (RF-INT-04).

| Escenario | Cambio | Flujo máximo | Corte mínimo |
|---|---|---|---|
| Base | — | **1 250 kg/mes** | AN→TA 150, AS→TA 100, AN→PR 500, AS→PR 300, AS→CD 200 |
| Taller ampliado | Rutas al taller ×2 | **1 400 kg/mes** | S→AN 800, S→AS 600 (la entrada pasa a ser el límite) |
| Planta en mantenimiento | Rutas a la planta ÷2 | **850 kg/mes** | AN→TA 150, AS→TA 100, AN→PR 250, AS→PR 150, AS→CD 200 |

**Comprobación manual del escenario base.** El corte {S, AN, AS} | {TA, PR, CD, ES, T} suma 150 + 100 + 500 + 300 + 200 = 1 250. Por el teorema de flujo máximo y corte mínimo, ningún flujo puede ser mayor.

**Recomendaciones**

1. Ampliar las rutas al taller sube el total un 12 % y además deja la entrada como límite. Después de eso, crecer exige más centros de acopio.
2. Si la planta entra en mantenimiento, la red pierde 400 kg/mes (−32 %). Conviene un convenio de respaldo con otra planta.
3. Las rutas fuera del corte, como AN→AS (400 kg), tienen holgura. Ampliarlas no aumenta el flujo, así que no conviene invertir en ellas.
