# Innovación en la Sociedad

Análisis social, ético y ambiental de EcoRAEE Cloud (RF-IN-01 a RF-IN-05).

## 1. Mapa de actores e intereses (RF-IN-01)

| Actor | Interés | Poder sobre el sistema | Visibilidad |
|---|---|---|---|
| Municipio y Ministerio del Ambiente | Cumplir la normativa de RAEE y reportar cifras | Alto: regula y financia | Alta |
| Plantas de reciclaje | Recibir volumen constante y valioso | Alto: fijan precios y capacidad | Alta |
| Colegios, oficinas y hogares | Deshacerse de equipos de forma segura | Bajo | Media |
| Técnicos y talleres | Reparar y vender o donar | Medio | Media |
| Escuelas y organizaciones beneficiarias | Recibir equipos que funcionen | Bajo | Baja |
| **Recicladores de base** | Ingresos por recolectar y desarmar | Muy bajo | **Muy baja: suelen quedar fuera de los sistemas formales** |
| **Comunidades cerca de rellenos y plantas** | No recibir contaminación | Muy bajo | **Muy baja** |
| Proveedor de nube (AWS) | Venta de servicios | Alto: dependencia tecnológica | Baja para el usuario |

**Asimetría principal:** quienes deciden (plantas y municipio) no son quienes cargan el riesgo, que son los recicladores de base y los vecinos de las plantas.

## 2. Top-down frente a bottom-up (RF-IN-02)

| | Top-down | Bottom-up |
|---|---|---|
| Ejemplo | El municipio obliga a todos los centros a usar la plataforma | Un colegio y un taller la prueban y otros se suman |
| A favor | Cobertura rápida y datos comparables | Uso real, confianza, adaptación local |
| En contra | Resistencia y datos de mala calidad para «cumplir» | Crece lento y puede dejar fuera a los pequeños |

**Propuesta híbrida:** piloto bottom-up con un colegio, dos centros y una asociación de recicladores. Con esos datos se negocia un acuerdo top-down con el municipio.

## 3. Evaluación ética y matriz de riesgos (RF-IN-03)

| Riesgo | Tipo | Prob. | Impacto | Mitigación en el diseño |
|---|---|---|---|---|
| Fotos con datos personales (pantallas encendidas, etiquetas) | Privacidad | Media | Alto | Bucket privado, enlaces de 120 s, solo roles autorizados (RN-07); guía para fotografiar sin datos |
| Discos con información del donante | Privacidad | Alta | Alto | **Implementado (RN-09):** la evaluación exige declarar qué pasó con los datos; un equipo reutilizable o reparable no sale sin borrado seguro. Ver §3.1 |
| Recicladores de base desplazados por el circuito formal | Exclusión | Media | Alto | Rol «operador» abierto a asociaciones de recicladores; indicador de participación |
| Brecha digital de centros pequeños | Acceso | Alta | Medio | Interfaz móvil simple, botones grandes, textos claros |
| Dependencia de AWS | Dependencia tecnológica | Baja | Medio | PostgreSQL y Python estándar; `run_local.py` funciona sin nube |
| Datos de la red usados para fijar precios contra los centros pequeños | Poder y propiedad | Baja | Medio | Los datos pertenecen a la red de centros, no al proveedor; acuerdo de uso |
| Equipos «reciclados» que terminan en botaderos | Justicia ambiental | Media | Alto | Cierre con acta obligatoria (RN-08) y auditoría |

### 3.1 Cambio de diseño que salió de este análisis (RN-09)

El riesgo con probabilidad y impacto más altos de la matriz era **«discos con información del donante»**. Un colegio entrega una laptop con notas de estudiantes; si se repara y se dona a otra escuela, esos datos viajan con ella. Antes, el sistema solo tenía «borrado seguro» como recomendación. Ahora es una regla:

| Capa | Cambio |
|---|---|
| Interfaz | El técnico no puede guardar la evaluación sin elegir **«Datos del donante»**: borrados de forma segura, no tiene almacenamiento, o el disco se destruye en la planta |
| API (`trazabilidad`) | Campo obligatorio `borrado_datos`; si el equipo es reutilizable o reparable y se eligió «se destruye en la planta», responde 400 con un mensaje claro |
| Base de datos | `CHECK evaluacion_rn09_borrado`: aunque alguien salte la API, la base lo rechaza (`database/08_borrado_seguro.sql`) |
| Pruebas | `test_2_ciclo_completo` prueba el 422 sin el campo, el 400 de la API y el rechazo directo en SQL |
| Trazabilidad | Cada evaluación guarda la declaración y el técnico responsable. Queda en el historial y en la auditoría |

**Por qué así y no de otra forma:** se pide una declaración y no una casilla «sí/no», porque hay equipos sin disco (un monitor) y equipos cuyo disco se destruye en la planta. Una casilla obligatoria llevaría a marcar «sí» sin pensar. Con tres opciones, cada caso tiene una respuesta honesta.

## 4. Intervención propuesta (RF-IN-04)

**Ruta Segunda Vida:** los colegios entregan equipos y reciben a cambio un informe del destino de cada uno. Los equipos reparables vuelven a escuelas rurales. Una asociación de recicladores opera uno de los centros de acopio.

| Indicador | Línea base | Meta del piloto | Fuente |
|---|---|---|---|
| Equipos con trazabilidad cerrada | 0 % | 90 % | `v_indicadores.trazabilidad_completa` |
| Equipos reutilizados o reparados | Desconocido | 30 % | Clasificación en `dispositivo` |
| Kg desviados de disposición final | Desconocido | 70 % del peso | Vista Resumen |
| Recicladores de base con usuario activo | 0 | 5 | Tabla `usuario` |
| Escuelas beneficiadas | 0 | 3 | Transferencias a centros beneficiarios |

**Participación:** una reunión mensual con colegios, recicladores y la escuela para revisar los indicadores, y un buzón de sugerencias en la plataforma (mejora futura).

## 5. Escenario futuro y reflexión (RF-IN-05)

**2030.** Cada RAEE de Pichincha tiene un código desde que se entrega. Las escuelas rurales piden equipos por la plataforma. Los recicladores de base son socios del circuito formal y cobran por kilo trazado. El municipio publica cada mes cuántos kilos se reutilizaron.

**Riesgo del mismo futuro:** si la plataforma solo mide kilos, premia volumen y no calidad. Por eso los indicadores incluyen personas (recicladores, escuelas) y no solo peso.

**Reflexión crítica:** la tecnología no resuelve sola el problema. Trazar un equipo no sirve si nadie tiene incentivos para repararlo. El valor del proyecto está en hacer visible lo que pasa, para que la comunidad pueda exigir mejores decisiones.

## 6. Pitch (5 minutes, English)

> **[0:00 – Hook]** Every year, Ecuador throws away thousands of tons of electronics. Ask any school where its old computers went. Nobody knows.
>
> **[0:30 – Problem]** Collection centers, repair shops and recycling plants each keep their own spreadsheets. Devices get lost. Working laptops get shredded. And the informal recyclers who do most of the work stay invisible.
>
> **[1:15 – Solution]** EcoRAEE Cloud gives every device a code and a visible route: registered, collected, evaluated, repaired or recycled, and closed. Each step has a responsible person and a photo. Rules live in the database, so nobody can skip a step.
>
> **[2:15 – Demo]** A school registers a batch. The collection center receives it. A technician evaluates a laptop as repairable and uploads a photo. The coordinator sends it to the repair shop. The system only shows routes with capacity left this month. The repair shop confirms arrival with a photo. Two weeks later, the laptop is in a rural school, and the school that donated it can see the whole story.
>
> **[3:15 – Network intelligence]** Using max-flow, we know the network can move 1,250 kg per month, and exactly which five routes are the bottleneck. Doubling the repair-shop routes raises capacity by 12 %.
>
> **[3:45 – Impact and ethics]** Our pilot targets 90 % of devices fully traced, 30 % reused, and five informal recyclers with active accounts. Photos are private, links expire in two minutes, and the system runs on open technology.
>
> **[4:30 – Ask]** We are looking for one school, two collection centers and one recyclers' association to run a one-month pilot. Give every device a second life, and give every person in the chain a voice.
