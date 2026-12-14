# EcoRAEE Cloud · Parte III

Este paquete contiene FastAPI, el frontend React compilado para publicación estática, el esquema para RDS PostgreSQL, la migración de SQLite, dos plantillas de CloudFormation y una prueba integral. La carpeta `app` se puede ejecutar localmente con SQLite.

## Ejecutar en local

Desde la raíz del proyecto, con Python 3.11 o superior:

```powershell
python -m pip install -r app/requirements.txt
python -m uvicorn main:app --app-dir app --reload
```

Abre [EcoRAEE en local](http://127.0.0.1:8000). FastAPI sirve el frontend ya compilado y crea una base SQLite local si hace falta. Las evidencias están disponibles al iniciar sesión en el entorno conectado a S3.

Para editar la interfaz, usa Node.js 20.19+ o 22.12+, mantén FastAPI abierto y ejecuta:

```powershell
cd frontend
npm ci
npm run dev
```

Vite reenvía las rutas de la API a FastAPI durante el desarrollo. Ejecuta `npm run build` dentro de `frontend` para actualizar los archivos que FastAPI y S3 sirven desde `app/dist`.

## Arquitectura

```mermaid
flowchart LR
    U[Navegador] -->|HTTPS| C[CloudFront]
    C -->|OAC| F[S3 frontend privado]
    C -->|Origen VPC · TCP 8000| A[FastAPI en EC2 privada]
    A -->|TLS verificado · IAM| D[RDS PostgreSQL privado]
    A -->|Rol EC2 y endpoint VPC| E[S3 evidencias privado]
    U -->|HTTPS · enlace firmado temporal| E
    M[Systems Manager] -->|Administración| A
```

El frontend usa rutas relativas `/api/`. CloudFront publica los archivos de S3 y reenvía las solicitudes de la API a EC2 sin caché. El navegador abre imágenes mediante enlaces firmados por 120 segundos. Para un lote se pueden cargar, consultar y eliminar evidencias PNG, JPEG o PDF de hasta 5 MiB.

La instancia EC2 obtiene credenciales temporales de su perfil IAM. PostgreSQL usa el usuario de aplicación `ecoraee_app` con permisos de lectura y escritura sobre las tablas funcionales. El administrador de RDS se usa durante la migración y la política temporal se elimina al finalizar. La cuenta `equipo` corresponde a la aplicación y su contraseña se entrega por separado. Los usuarios IAM se aprovisionan sin contraseña de consola ni claves de acceso.

## Reproducir en una cuenta autorizada

Requiere Python 3.11 o superior, AWS CLI v2 y una sesión con permisos para crear los recursos de ambas plantillas. Usa el archivo SQLite original como entrada. El paquete excluye datos migrados y contraseñas.

```powershell
python deploy.py --region us-east-1 --prefijo ecoraee-demo --sqlite "C:/ruta/data/ecoraee.sqlite3" --acceso "C:/ruta/Acceso-EcoRAEE.txt"
```

El comando prepara una copia de lectura de SQLite, crea la red y los servicios, instala FastAPI por Systems Manager y publica el frontend. La migración conserva identificadores, relaciones y secuencias de SQLite. PostgreSQL registra los conteos en `migraciones` para evitar aplicar dos veces el mismo conjunto de datos.

## Ejecutar la prueba

```powershell
python smoke.py https://DOMINIO.cloudfront.net "C:/ruta/Acceso-EcoRAEE.txt"
```

La prueba crea registros temporales y verifica lecturas y actualizaciones de actores, lotes y movimientos. También comprueba las restricciones de datos y la carga, lectura firmada y eliminación de una imagen de prueba. Los registros temporales se eliminan al finalizar.

## Operación

- AWS Systems Manager administra EC2 sin abrir SSH. En la instancia, `systemctl status ecoraee` muestra el estado del servicio y `journalctl -u ecoraee` muestra el registro.
- Los stacks `<prefijo>-core` y `<prefijo>-edge` contienen los identificadores en sus salidas. Las evidencias tienen versionado y las versiones anteriores expiran después de 30 días.
- La arquitectura académica usa una instancia EC2 y RDS en una sola zona. RDS conserva copias automáticas durante siete días.
- EC2, RDS y NAT Gateway generan cargos mientras están aprovisionados. Para retirar un entorno, elimina primero el stack de borde y luego el principal, previa conservación de los datos. CloudFormation conserva los buckets y genera una instantánea de RDS.

El despliegue original se retiró de AWS. Para reproducirlo, sigue los pasos anteriores.
