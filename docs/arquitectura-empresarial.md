# Arquitectura Empresarial e Industrial

Marco: **TOGAF ADM** simplificado, con fases A a F. Se eligió porque separa negocio, datos, aplicaciones y tecnología, que son las mismas capas del proyecto, y porque su análisis de brechas conecta directamente con la hoja de ruta (RF-AE-05).

## 1. Contexto y propuesta de valor (RF-AE-01)

En Quito y los cantones cercanos, los residuos de aparatos eléctricos y electrónicos (RAEE) pasan por:

- colegios, oficinas y hogares que los entregan
- centros de acopio
- talleres de reacondicionamiento
- plantas de reciclaje
- celdas de disposición final

Cada actor registra a su manera. Nadie sabe con certeza dónde está un equipo ni qué pasó con él.

**Propuesta de valor:** una sola plataforma donde cada equipo tiene un código, una ruta visible y evidencia en cada paso, desde la entrega hasta su destino final. Así se puede demostrar qué se reutilizó, qué se recicló y qué se dispuso.

| Actor | Objetivo | Capacidad que necesita |
|---|---|---|
| Generador | Entregar sin trámites y saber qué pasó | Registro de lotes, consulta de trazabilidad |
| Operador de acopio | Recibir y ordenar la carga | Recepción por lote, inventario por centro |
| Técnico | Decidir el mejor destino | Evaluación y clasificación con evidencia |
| Coordinador | Mover la carga sin saturar rutas | Planificación con capacidad y flujo máximo |
| Gestor o beneficiario | Confirmar lo que recibe | Llegada con foto, valorización y cierre |
| Administración | Rendir cuentas | Indicadores y auditoría |

**Principios de arquitectura**

1. Un equipo, un código, una historia.
2. Ningún cambio sin responsable ni evidencia.
3. Cada rol ve y hace solo lo suyo.
4. Las reglas viven en la base de datos, no solo en la pantalla.
5. Todo el entorno se puede recrear desde el repositorio.

## 2. Arquitectura actual AS-IS (RF-AE-02)

| Capa | Situación |
|---|---|
| Negocio | Entregas por llamada o correo; cada centro decide por su cuenta |
| Datos | Hojas de cálculo separadas, sin código único, fotos en celulares personales |
| Aplicaciones | Ninguna compartida |
| Tecnología | Computadores de cada centro, sin respaldo |

**Problemas**

- No se puede demostrar el destino final de un equipo.
- Hay rutas saturadas y camiones vacíos al mismo tiempo.
- Se pierden evidencias.
- Equipos reutilizables terminan triturados.

### BPMN AS-IS

```mermaid
flowchart LR
  subgraph Generador
    A([Tiene equipos viejos]) --> B[Llama a un centro]
  end
  subgraph Acopio
    B --> C[Recibe sin registro formal]
    C --> D{¿Espacio?}
    D -- No --> E[Rechaza o acumula]
    D -- Sí --> F[Anota en su hoja de cálculo]
  end
  subgraph Tratamiento
    F --> G[Envía a la planta disponible]
    G --> H[Tritura todo]
    H --> I([Sin constancia de destino])
  end
```

## 3. Arquitectura objetivo TO-BE (RF-AE-02, RF-AE-04)

| Vista | Componentes |
|---|---|
| **Negocio** | 7 roles (matriz en `backend/trazabilidad/rutas.py`, función `exigir` en `backend/comun/sesion.py`); proceso único con 9 estados; reglas RN-01 a RN-08 |
| **Información** | Modelo relacional en 3FN (`database/README.md`); evidencias en S3; indicadores en vistas |
| **Aplicaciones** | Frontend web (S3 + CloudFront) y 4 microservicios FastAPI: `auth`, `trazabilidad` (lotes, dispositivos, evaluaciones, transferencias, auditoría), `evidencias` y `red` (flujo máximo con `math/flujo.py`). Se comunican por HTTP con Cloud Map (`backend/README.md`) |
| **Tecnología** | AWS: VPC segmentada, ALB interno, ECR y ECS Fargate, Cloud Map, RDS PostgreSQL, S3, CloudFront, IAM, CloudWatch, Budgets, CloudFormation (`infrastructure/README.md`) |

### BPMN TO-BE

```mermaid
flowchart LR
  subgraph Generador
    A([Equipos para entregar]) --> B[Registra lote y equipos]
  end
  subgraph Operador
    B --> C[Recibe el lote en su centro]
  end
  subgraph Técnico
    C --> D[Evalúa y sube foto]
    D --> E{Clasificación}
  end
  subgraph Coordinador
    E -- Reutilizable o reparable --> F[Envía al taller]
    E -- Reciclable --> G[Envía a la planta]
    E -- No recuperable --> H[Envía a disposición]
    F & G & H --> I{¿Ruta con capacidad?}
    I -- No --> J[Elige otra ruta o espera al próximo mes]
  end
  subgraph Centro destino
    I -- Sí --> K[Confirma llegada con foto]
    K --> L[Asigna, valoriza o dispone]
  end
  subgraph Cierre
    L --> M[Sube acta y cierra trazabilidad]
    M --> N([Historial completo y verificable])
  end
```

## 4. Análisis de brechas (RF-AE-05)

| Brecha | AS-IS | TO-BE | Cómo se cierra | Dependencia | Riesgo |
|---|---|---|---|---|---|
| Identificación | Sin código | Código único por lote y equipo | Tablas `lote` y `dispositivo` | — | Bajo |
| Trazabilidad | Hojas sueltas | Historial automático | Trigger `registrar_historial` | Identificación | Bajo |
| Evidencia | Celulares personales | S3 privado con enlace firmado | Módulo de evidencias | Nube | Medio: conectividad en campo |
| Decisión de destino | Criterio de cada centro | Regla por clasificación | `DESTINOS` + evaluación técnica | Capacitar a técnicos | Medio |
| Capacidad | Desconocida | Flujo máximo por escenario | `math/flujo.py` + vista Red | Datos de rutas reales | Medio: datos iniciales sintéticos |
| Rendición de cuentas | Ninguna | Indicadores y auditoría | Vistas e informe | Uso constante | Bajo |

## 5. Hoja de ruta (RF-AE-06)

| Fase | Semanas | Entregable | Criterio de salida |
|---|---|---|---|
| 1. Base | 1–5 | Contexto, AS-IS, reglas formales, modelo ER | Revisión del ARB |
| 2. MVP | 6–10 | Base de datos, API, VPC/IAM, grafo | CP-01 a CP-05 aprobados |
| 3. Integración | 11–14 | Frontend, flujo máximo con datos reales, CloudWatch | CP-06 a CP-14 aprobados |
| 4. Piloto | 15–16 | 1 colegio + 2 centros de acopio reales durante un mes | 90 % de equipos con trazabilidad cerrada |
| 5. Escala | Después del semestre (contenedores adelantados a la Parte III) | Más centros, app móvil sin conexión, **contenedores (hecho: 4 microservicios en ECS Fargate)** | Decisión del ARB con costos reales (acta ARB-02) |

## 6. Gobierno

**Architecture Review Board (ARB):** el docente tutor, un estudiante por asignatura y, en el piloto, un representante de los centros. Se reúne al final de cada fase.

| Criterio para aprobar un cambio | Pregunta |
|---|---|
| Alineación | ¿Ayuda a cerrar la trazabilidad de más equipos? |
| Reglas | ¿Respeta RN-01 a RN-08 y tiene prueba automática? |
| Seguridad | ¿Mantiene el mínimo privilegio y los datos privados? |
| Costo | ¿Cabe en el presupuesto mensual de AWS Budgets? |
| Reproducibilidad | ¿Se despliega con `deploy.py` sin pasos manuales? |

### Acta modelo del ARB

> **Fecha:** ___ · **Fase:** ___ · **Asistentes:** ___
>
> **Cambio propuesto:** ___
>
> **Evaluación:** Alineación ☐ Reglas ☐ Seguridad ☐ Costo ☐ Reproducibilidad ☐
>
> **Decisión:** Aprobado ☐ Aprobado con condiciones ☐ Rechazado ☐ · **Responsable y fecha de revisión:** ___

### Actas registradas

**ARB-01 · Paso de monolito en EC2 a microservicios en ECS Fargate**

> **Fecha:** 2026-12-15 · **Fase:** 3. Integración (Parte III de Cloud) · **Asistentes:** Daniel García, Diego García, Ariel Pereira
>
> **Cambio propuesto:** dividir el backend monolítico en 4 microservicios (`auth`, `trazabilidad`, `evidencias`, `red`) con Dockerfile, ECR y ECS Fargate detrás de un ALB interno.
>
> **Evaluación:**
> - Alineación ☑: cada capacidad de negocio (identidad, trazabilidad, evidencias, logística) queda en su propio servicio y se puede escalar por separado.
> - Reglas ☑: RN-01 a RN-08 siguen en la base. La llegada con foto usa una saga con compensación para no dejar evidencias huérfanas (CP-16).
> - Seguridad ☑: un rol IAM por servicio y solo `evidencias` toca S3; `/interno` bloqueado desde internet.
> - Costo ☐ con condición: unos 3,9 USD por día encendido, más que el monolito en EC2. Se acepta solo para demos y se apaga después.
> - Reproducibilidad ☑: `deploy.py` crea los 3 stacks sin pasos manuales.
>
> **Decisión:** Aprobado con condiciones. **Condiciones:** base de datos compartida (documentado como deuda técnica); apagar con `--tareas 0` o borrar los stacks al terminar cada demo.
> **Responsable y fecha de revisión:** Equipo Dinamita, al cerrar el piloto (fase 4).

**ARB-02 · Regla RN-09 de borrado seguro (viene de Innovación en la Sociedad)**

> **Fecha:** 2026-12-16 · **Fase:** 3. Integración · **Asistentes:** Daniel García, Diego García, Ariel Pereira
>
> **Cambio propuesto:** volver obligatoria la declaración de borrado de datos en la evaluación técnica (`innovation/README.md` §3.1).
>
> **Evaluación:**
> - Alineación ☑: protege a los donantes, que son los colegios que más equipos entregan.
> - Reglas ☑: nueva RN-09 con CHECK en la base y prueba automática.
> - Seguridad ☑: reduce el riesgo de privacidad más alto de la matriz.
> - Costo ☑: sin costo adicional.
> - Reproducibilidad ☑: migración idempotente aplicada por la tarea de migraciones.
>
> **Decisión:** Aprobado. **Responsable y fecha de revisión:** el técnico evaluador del piloto, al primer mes.
