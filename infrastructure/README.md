# Arquitectura en la Nube

EcoRAEE Cloud corre como **4 microservicios en Amazon ECS con AWS Fargate** (Parte III, Alternativa A). Todo el entorno se crea desde tres plantillas de CloudFormation (RF-CL-05, RNF-09).

| Archivo | Para qué |
|---|---|
| `infra.json` | Stack `ecoraee-core`: VPC, subredes, NAT, ALB interno, ECR, clúster ECS, Cloud Map, RDS, S3, IAM, CloudWatch, SNS y presupuesto |
| `servicios.json` | Stack `ecoraee-servicios`: definición de tarea, servicio ECS, nombre en Cloud Map, autoescalado y alarma de CPU de cada microservicio, más la tarea de migraciones |
| `edge.json` | Stack `ecoraee-edge`: CloudFront con OAC para S3 y VPC Origin hacia el ALB interno |
| `deploy.py` | Construye y sube las imágenes, despliega los tres stacks y migra la base; se puede volver a ejecutar |
| `smoke.py` | Prueba de humo contra la URL desplegada |
| `compose/nginx.conf` | Puerta de entrada local con las mismas reglas por ruta que el ALB (`docker-compose.yml`) |

## Evolución desde la Parte II

| Parte II (EC2) | Parte III (microservicios) | Motivo |
|---|---|---|
| Una API FastAPI en una EC2 | 4 servicios independientes en Fargate | Cada módulo se despliega, escala y falla por separado |
| Código copiado por SSM | Imágenes Docker versionadas en ECR | Despliegue reproducible; rollback a la imagen anterior |
| CloudFront → EC2 | CloudFront → ALB interno → servicio según la ruta | Un solo punto de entrada; el ALB reparte y revisa la salud |
| Un rol de instancia con todos los permisos | Un rol de tarea por servicio | Solo `evidencias` toca S3 |
| Un log | Un grupo de logs por servicio + Container Insights | Se ve qué servicio falla y cuánto consume |
| Sin autoescalado | Autoescalado por CPU (1 a 3 tareas) | Escalabilidad (RNF-05) |

## Microservicios

| Servicio | Responsabilidad | Rutas públicas (regla del ALB) | Llama a |
|---|---|---|---|
| `auth` | Usuarios, inicio y cierre de sesión, validación de tokens | `/api/login`, `/api/logout`, `/api/yo`, `/api/auth/*` | — |
| `trazabilidad` | Lotes, dispositivos, evaluaciones, transferencias, historial, cierre, indicadores y auditoría | Todo lo demás bajo `/api/*` (acción por defecto) | `auth`, `evidencias` |
| `evidencias` | Validar, guardar en S3, mostrar con enlace firmado de 120 s y eliminar evidencias | `/api/evidencias/*`, `/api/dispositivos/*/evidencias` | `auth` |
| `red` | Centros, rutas, escenarios y flujo máximo (Edmonds-Karp) | `/api/centros`, `/api/rutas`, `/api/escenarios*`, `/api/red/*` | `auth` |

Cada servicio publica su Swagger en `/api/<servicio>/docs`.

**Comunicación entre servicios.** Es HTTP directo de tarea a tarea, con nombres de **Cloud Map** (`auth.ecoraee.local`, `evidencias.ecoraee.local`). Las rutas `/interno/*` no pasan por el ALB y exigen el token compartido `ECORAEE_TOKEN_INTERNO`, que guarda Secrets Manager.

- **Validar la sesión.** En cada petición, `trazabilidad`, `evidencias` y `red` llaman a `GET auth/interno/sesion`.
- **Confirmar una llegada o cerrar un equipo (saga con compensación):**
  1. `trazabilidad` pide a `evidencias` que guarde la foto (`POST /interno/evidencias`).
  2. Luego confirma el cambio en la base.
  3. Si la base lo rechaza, pide a `evidencias` que borre la foto (`DELETE /interno/evidencias/{id}`).
- **Errores de comunicación.** Si un servicio no responde en 3 s (conexión) u 8 s (respuesta), el que llama devuelve **503** con un mensaje claro y escribe `error de comunicación` en su log. No cambia ningún dato (prueba `test_7_servicio_caido`).

**Base de datos compartida.** Los 4 servicios usan la misma RDS PostgreSQL. Es una decisión consciente: las reglas RN-01 a RN-08 viven en triggers que cruzan dispositivos, transferencias y evidencias. Separarlas en una base por servicio rompería esas garantías. Si la plataforma crece, el siguiente paso sería un usuario de base por servicio con permisos solo sobre sus tablas.

## Diagrama

Para Lucidchart con íconos oficiales de AWS, los componentes y flechas son exactamente estos:

```mermaid
flowchart LR
  U[Usuario] -->|HTTPS| CF[CloudFront]
  CF -->|OAC| S3F[(S3 frontend)]
  CF -->|/api/* · VPC Origin| ALB
  subgraph VPC 10.84.0.0/16
    subgraph Pública
      NAT[NAT Gateway]
    end
    subgraph "Privadas app (2 zonas)"
      ALB[ALB interno<br/>reglas por ruta]
      subgraph "ECS Fargate · clúster ecoraee-core"
        AUTH[auth]
        TRZ[trazabilidad]
        EVI[evidencias]
        RED[red]
      end
      CM[Cloud Map<br/>ecoraee.local]
    end
    subgraph Privadas datos
      RDS[(RDS PostgreSQL 16)]
    end
  end
  ALB --> AUTH & TRZ & EVI & RED
  TRZ -. /interno/sesion .-> AUTH
  EVI -. /interno/sesion .-> AUTH
  RED -. /interno/sesion .-> AUTH
  TRZ -. /interno/evidencias .-> EVI
  AUTH & TRZ & EVI & RED -->|IAM auth + TLS| RDS
  EVI -->|Gateway endpoint| S3E[(S3 evidencias)]
  ECR[(ECR · 4 repositorios)] -->|imágenes vía NAT| AUTH & TRZ & EVI & RED
  SM[Secrets Manager<br/>token interno] --> AUTH & TRZ & EVI & RED
  AUTH & TRZ & EVI & RED -. logs .-> CW[CloudWatch Logs,<br/>Container Insights y alarmas]
  CW --> SNS[SNS correo]
  B[AWS Budgets] --> SNS
```

## Matriz de servicios y responsabilidades

| Servicio AWS | Uso | Seguridad aplicada |
|---|---|---|
| CloudFront | Única entrada pública, HTTPS | OAC al bucket; el ALB solo es alcanzable por la VPC Origin |
| S3 frontend | HTML, CSS, JS | Bloqueo de acceso público, cifrado, versionado |
| ALB interno | Enruta `/api/*` a cada servicio por ruta; chequea `/salud` | Sin IP pública; su grupo de seguridad solo acepta CloudFront |
| ECR | 4 repositorios, uno por servicio | Etiquetas inmutables, escaneo al subir, conserva las 5 últimas |
| ECS Fargate | 3 servicios de 0,25 vCPU y 0,5 GB; `auth` con 0,5 vCPU y 1 GB (el hash PBKDF2 del login usa CPU, ver RNF-01) | Subredes privadas, sin IP pública, despliegue con rollback automático (circuit breaker) |
| Cloud Map | DNS interno `*.ecoraee.local` | Solo resuelve dentro de la VPC |
| Secrets Manager | Token interno y clave maestra de RDS | Solo el rol de ejecución lee el token; solo la migración lee la clave maestra, y solo durante el despliegue |
| RDS | PostgreSQL | Subredes privadas, solo desde el SG de las tareas, IAM auth, TLS verify-full, cifrado, backups 7 días |
| S3 evidencias | Fotos y PDF (`evidencias/`) | Privado, cifrado, solo TLS, URLs firmadas de 120 s; solo el rol de `evidencias` escribe |
| CloudWatch | Logs, Container Insights, métricas y alarmas | Retención de 14 días |
| SNS y Budgets | Avisos por correo | El tema solo acepta publicaciones de CloudWatch y Budgets de la misma cuenta |

## Red y grupos de seguridad (RF-CL-03)

| Subred | CIDR | Zona | Ruta por defecto | Contiene |
|---|---|---|---|---|
| Pública | 10.84.1.0/24 | A | Internet Gateway | NAT Gateway |
| App A / App B | 10.84.2.0/24, 10.84.5.0/24 | A / B | NAT | ALB interno y tareas Fargate |
| Datos A / B | 10.84.3.0/24, 10.84.4.0/24 | A / B | Ninguna (aisladas) | RDS |

| Grupo | Entrada permitida |
|---|---|
| `AlbSg` | 80 desde el grupo de la VPC Origin de CloudFront |
| `AppSg` (tareas) | 8000 desde `AlbSg` y desde el propio `AppSg` (llamadas entre servicios) |
| `DbSg` | 5432 desde `AppSg` |

## IAM con mínimo privilegio (RF-CL-04)

| Identidad | Puede | No puede |
|---|---|---|
| `ExecutionRole` (lo usa ECS) | Descargar imágenes de ECR, escribir logs, leer el token interno | Leer datos de la aplicación |
| `RoleAuth`, `RoleTrazabilidad`, `RoleRed` | Conectarse a RDS como `ecoraee_app`; ECS Exec | Tocar S3 |
| `RoleEvidencias` | Lo mismo, más leer, escribir y borrar en `evidencias/*` | Listar buckets, leer el frontend |
| `RoleMigraciones` | Leer la clave maestra de RDS | Existe sin permisos fuera del despliegue (`Bootstrap=false`) |
| Usuario `ecoraee_app` en PostgreSQL | SELECT/INSERT/UPDATE/DELETE en `ecoraee` | Crear o borrar tablas |
| Grupo Publishers | Subir archivos al bucket del frontend | Tocar evidencias o la base |
| Grupo Reviewers | Ver el stack núcleo | Cambiar recursos |

No hay credenciales en el código: cada tarea obtiene credenciales temporales de su rol y firma su token de RDS. El token interno llega como variable de entorno desde Secrets Manager.

**Prueba CP-11.** Con ECS Exec dentro de la tarea `trazabilidad`, intenta subir a S3: da AccessDenied. En `evidencias` funciona.

```bash
aws ecs execute-command --cluster ecoraee-core --task <id> --container trazabilidad --interactive --command "python -c \"import boto3; boto3.client('s3').put_object(Bucket='<bucket>', Key='evidencias/x', Body=b'x')\""
```

## Monitoreo (RF-CL-06)

- **Logs.** Cada servicio escribe en `/ecoraee/ecoraee-core/<servicio>`, una línea por petición: `servicio=red POST /api/escenarios/1/flujo status=200 45ms`.
- **Errores de comunicación.** Quedan en el log como `servicio=evidencias ruta=/interno/evidencias error de comunicación`.
- **Container Insights.** CPU, memoria y red por servicio y por tarea.
- **Métrica propia.** El filtro `"status=5"` cuenta los errores 5xx de los 4 servicios en `EcoRAEE/Errores5xx`.
- **Alarmas** (todas avisan por SNS):

  | Alarma | Condición |
  |---|---|
  | `AlarmApiErrors` | Más de 5 errores 5xx en 5 min |
  | `AlarmLatency` | p95 del ALB > 2 s durante 10 min |
  | `AlarmUnhealthy<Servicio>` (×4) | El servicio se queda sin tareas sanas durante 3 min |
  | `AlarmCpu<Servicio>` (×4) | CPU del servicio > 80 % durante 10 min |
  | `AlarmDbCpu`, `AlarmDbStorage` | CPU de RDS > 80 %; menos de 2 GB libres |

**Prueba CP-14.** Apaga `evidencias` con `aws ecs update-service --cluster ecoraee-core --service evidencias --desired-count 0` y luego confirma la llegada de un equipo. Debe pasar esto:

- La app muestra «El servicio de evidencias no responde».
- El log de `trazabilidad` registra el error.
- `AlarmUnhealthyEvidencias` pasa a ALARM.
- Llega el correo de SNS.

## Escalabilidad y resiliencia (RF-CL-07, RNF-02, RNF-05)

- **Autoescalado.** Cada servicio escala de 1 a 3 tareas cuando la CPU media pasa de 60 %.
- **Dos zonas.** Las tareas se reparten en las zonas A y B, y si una tarea falla el chequeo del ALB, ECS la reemplaza.
- **Despliegue sin caída.** Usa 100 % mínimo y 200 % máximo. Si la imagen nueva no arranca, el circuit breaker vuelve a la anterior.
- **Actualizar un solo servicio.** `python infrastructure/deploy.py --cuenta … --solo red` reconstruye solo `red`; los otros 3 no se reinician.
- **Pendiente por costo.** RDS Multi-AZ (duplica el costo de la base) y un NAT por zona. Los backups de 7 días permiten restaurar a un punto en el tiempo.

## Rendimiento (RNF-01)

Prueba repetible: `python infrastructure/carga.py <url> --clave …` (100 peticiones por operación, 5 usuarios simultáneos). Resultados completos en `evidence/RNF-01_rendimiento.txt`.

| Operación | Objetivo p95 | Antes | Después |
|---|---|---|---|
| Lecturas (resumen, equipos, detalle, centros) | < 1 s | 711–1 030 ms ✗ | 154–180 ms ✓ |
| Cálculo de flujo máximo | < 2 s | 1 061 ms ✓ | 159 ms ✓ |
| Login | < 3 s | 4 603 ms ✗ | 2 878 ms ✓ (593 ms con un solo usuario) |

**Qué se cambió.**

1. **Pool de conexiones** (`backend/comun/db.py`). Antes cada petición abría dos conexiones nuevas a RDS, con TLS y token IAM: una en el servicio y otra en `auth` para validar la sesión. Ahora se reutilizan.
2. **`auth` con 0,5 vCPU.** El login es lento a propósito: PBKDF2 con 200 000 iteraciones. Bajar las iteraciones sería bajar la seguridad (RNF-03), así que se le dio más CPU solo a ese servicio.

Unos 110 ms de cada petición son la red desde Ecuador hasta us-east-2.

## Costos estimados (RNF-08)

Precios on-demand de us-east-1. Antes de presentar, confirmar con la [AWS Pricing Calculator](https://calculator.aws/).

| Recurso | Cálculo | USD/día | USD/mes (24/7) |
|---|---|---|---|
| Fargate | 3 tareas × (0,25 vCPU × 0,04048 + 0,5 GB × 0,004445) × h + `auth` (0,5 vCPU + 1 GB) | 1,48 | 44,4 |
| NAT Gateway + IPv4 | (0,045 + 0,005) × h + datos | 1,20 | 36,5 |
| ALB | 0,0225 × h + LCU | 0,60 | 18,0 |
| RDS db.t4g.micro + 20 GB | 0,016 × h + almacenamiento | 0,46 | 14,0 |
| Container Insights, logs y alarmas | Métricas por servicio | 0,10 | 3,0 |
| Secrets Manager | 2 secretos | 0,03 | 0,8 |
| ECR | ~3 GB de imágenes | 0,01 | 0,3 |
| S3, CloudFront, Cloud Map, SNS, Budgets | Capa gratuita | ≈ 0 | ≈ 0 |
| **Total** | | **≈ 3,9** | **≈ 118** |

**Control y optimización**

- **Etiquetas y presupuesto.** Todos los recursos llevan `Project=EcoRAEE`. AWS Budgets avisa al 80 % del gasto real y al 100 % del pronóstico (130 USD por defecto).
- **Apagar los servicios** sin borrar nada: `python infrastructure/deploy.py --cuenta … --tareas 0` baja Fargate a 0. El ALB y el NAT siguen cobrando unos 1,8 USD al día.
- **Mantenerlo solo para la demo.** Lo más barato es desplegar el día de la grabación y borrarlo al terminar: unos 4 USD.

## Desplegar

Requisitos:
- AWS CLI v2 con sesión iniciada **en la cuenta del equipo**.
- Docker en ejecución.
- Python 3.11 o superior con `pip install -r backend/requirements.txt`.

```bash
aws sts get-caller-identity          # confirma el ID de la cuenta
python infrastructure/deploy.py --cuenta <ID de 12 dígitos> --acceso Acceso-demo.txt --correo alertas@ejemplo.com
python infrastructure/smoke.py https://<dominio>.cloudfront.net Acceso-demo.txt
```

- **La primera vez tarda unos 25 minutos.** RDS y CloudFront son los recursos más lentos.
- **Si la sesión es de otra cuenta, no crea nada.** `--cuenta` lo comprueba antes de empezar.
- **La clave demo no se sube.** `Acceso-demo.txt` la guarda y `.gitignore` excluye `Acceso-*.txt`.

## Borrar todo

Los stacks se borran en este orden, porque `servicios` usa valores exportados de `core`:

```bash
aws cloudformation delete-stack --stack-name ecoraee-edge
aws cloudformation wait stack-delete-complete --stack-name ecoraee-edge
aws cloudformation delete-stack --stack-name ecoraee-servicios
aws cloudformation wait stack-delete-complete --stack-name ecoraee-servicios
aws cloudformation delete-stack --stack-name ecoraee-core
```

Al borrar `ecoraee-core` quedan tres cosas a propósito:
- los dos buckets S3 (`DeletionPolicy: Retain`);
- un snapshot final de RDS;
- en la cuenta, el rol vinculado al servicio de autoescalado. No cobra.

Los buckets y el snapshot sí cobran almacenamiento. Si ya no los necesitas, bórralos desde la consola (S3 y RDS → Snapshots).
