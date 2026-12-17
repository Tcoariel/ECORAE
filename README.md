# EcoRAEE Cloud

Plataforma de trazabilidad de residuos electrónicos (RAEE) para una red de economía circular. Proyecto Integrador de quinto semestre, UIDE, Ingeniería en Sistemas de Información.

Cada equipo recibe un código y recorre una ruta con responsable y evidencia en cada paso: registro, recolección, evaluación, reacondicionamiento, reciclaje o disposición, y cierre. Un módulo de flujo máximo calcula cuánto puede mover la red y dónde están los cuellos de botella.

## Estructura

| Carpeta | Contenido | Asignatura |
|---|---|---|
| `frontend/` | Interfaz web (HTML, CSS y JavaScript sin framework, colores UIDE) | Integrador |
| `backend/` | 4 microservicios FastAPI (auth, trazabilidad, evidencias, red), Dockerfiles y pruebas | Integrador / Nube |
| `database/` | Esquema, reglas, vistas, datos, consultas, índices y transacciones | Bases de Datos |
| `math/` | Lógica proposicional, grafo y flujo máximo (Edmonds-Karp) | Matemáticas Discretas |
| `infrastructure/` | CloudFormation (red, ECR, ECS Fargate, ALB, RDS), despliegue, costos y monitoreo | Arquitectura en la Nube |
| `innovation/` | Actores, ética, intervención, escenario futuro y pitch en inglés | Innovación en la Sociedad |
| `docs/` | Arquitectura empresarial, plan de pruebas y matriz de trazabilidad | Arquitectura Empresarial |
| `evidence/` | Salidas de pruebas y capturas por caso de prueba | Todas |

## Ejecutar en tu computadora

**Opción A, un proceso.** Requiere Python 3.11 o 3.12 (probado con 3.12). No hace falta instalar PostgreSQL, porque `pgserver` trae uno embebido.

```bash
pip install -r backend/requirements.txt pgserver
python run_local.py
```

Abre <http://127.0.0.1:8000>.

**Opción B, microservicios en contenedores.** Son los mismos contenedores que corren en ECS. Requiere Docker.

```bash
docker compose up --build
```

Abre <http://localhost:8080>. Todos los usuarios usan la clave **`ecoraee2026`**. En la pantalla de ingreso hay un botón por rol:

| Usuario | Rol | Qué puede hacer |
|---|---|---|
| `generador` | Generador | Registrar lotes y ver la ruta de sus equipos |
| `operador` | Operador de Acopio Norte | Recibir lotes y transferencias en su centro |
| `tecnico` | Técnico | Evaluar, clasificar y subir fotos |
| `coordinador` | Coordinador logístico | Enviar equipos entre centros, calcular flujo máximo, cerrar |
| `taller`, `reciclaje`, `disposicion` | Gestor de tratamiento | Confirmar llegadas con foto, valorizar y cerrar |
| `escuela` | Beneficiario | Confirmar los equipos recibidos |
| `admin` | Administración | Ver todo, incluida la auditoría |

**Recorrido sugerido para la demo**

Cada rol entra a **Inicio**, que lista solo lo que le toca hacer, con un botón por tarea:

1. `operador`: en «Lotes por recibir», pulsa «Recibir».
2. `tecnico`: en «Equipos por evaluar», pulsa «Evaluar» en EQ-001, elige «Reparable» y adjunta una foto.
3. `coordinador`: en «Listos para enviar», pulsa «Enviar» y elige el taller.
4. `taller`: en «Equipos que llegan a tu centro», pulsa «Confirmar llegada» con una foto.
5. `coordinador`: envía EQ-001 a la escuela.
6. `escuela`: confirma la llegada.
7. `coordinador`: en «Listos para cerrar», cierra el recorrido con el acta.

La pestaña «Equipos» busca cualquier equipo y abre su ficha: etapas del recorrido, siguiente paso, fotos e historial.

Para empezar de cero, borra `.pgdata/` y `backend/data/`.

## Pruebas

```bash
python math/test_flujo.py                                   # flujo máximo y corte mínimo
cd backend && python -m unittest -v test_api                # 4 microservicios contra PostgreSQL
python infrastructure/smoke.py http://127.0.0.1:8000 --clave ecoraee2026
```

El detalle de los casos CP-01 a CP-15 está en [`docs/pruebas.md`](docs/pruebas.md).

## Desplegar en AWS

Requisitos: AWS CLI v2 con sesión en la cuenta del equipo, y Docker.

```bash
python infrastructure/deploy.py --cuenta <ID de 12 dígitos> --acceso Acceso-demo.txt --correo tu-correo@ejemplo.com
```

`deploy.py` hace todo esto:
- construye las 4 imágenes y las sube a ECR;
- crea la VPC, el ALB interno, ECS Fargate, Cloud Map, RDS, S3, CloudFront, IAM, CloudWatch y el presupuesto;
- migra la base.

Se puede volver a ejecutar para actualizar, y con `--solo <servicio>` actualiza uno solo. Cuesta unos 3,9 USD al día encendido. Para apagar los servicios: `--tareas 0`.

Guía, costos, diagrama y cómo borrar todo: [`infrastructure/README.md`](infrastructure/README.md).

Cada servicio escribe su log en CloudWatch, en el grupo `/ecoraee/ecoraee-core/<servicio>`.

## Arquitectura

```mermaid
flowchart LR
  U[Navegador] -->|HTTPS| CF[CloudFront]
  CF -->|OAC| F[(S3 frontend)]
  CF -->|/api · VPC Origin| ALB[ALB interno]
  ALB --> AU[auth] & TR[trazabilidad] & EV[evidencias] & RE[red]
  TR & EV & RE -. Cloud Map .-> AU
  TR -. Cloud Map .-> EV
  AU & TR & EV & RE -->|TLS + IAM| D[(RDS PostgreSQL)]
  EV --> E[(S3 evidencias)]
  U -->|enlace firmado 120 s| E
  AU & TR & EV & RE -. logs .-> W[CloudWatch]
```

Los 4 servicios corren en ECS Fargate, con imágenes en ECR. El detalle está en [`infrastructure/README.md`](infrastructure/README.md) y en [`backend/README.md`](backend/README.md).
