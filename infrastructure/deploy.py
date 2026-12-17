"""Despliega EcoRAEE Cloud (microservicios en ECS Fargate) con la AWS CLI v2 y Docker.

    python infrastructure/deploy.py --cuenta 123456789012 --acceso Acceso-demo.txt --correo alertas@ejemplo.com

Pasos:
  1. Stack núcleo (infra.json): VPC, ALB interno, ECR, ECS, Cloud Map, RDS, S3, IAM, CloudWatch y presupuesto.
  2. Construye las 4 imágenes con Docker y las sube a ECR (etiqueta = fecha y hora).
  3. Stack de servicios (servicios.json) y tarea única de migraciones (crea el esquema la primera vez).
  4. Frontend a S3 y CloudFront (edge.json) hacia el ALB interno por VPC Origin.

Otros usos:
  --solo auth,red     reconstruye y actualiza solo esos servicios (los demás conservan su imagen)
  --tareas 0          apaga los 4 servicios sin borrar nada (--tareas 1 los vuelve a encender)

--cuenta es obligatorio: si la sesión de la AWS CLI pertenece a otra cuenta, no se crea nada.
"""
import argparse
import json
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time

RAIZ = Path(__file__).resolve().parent
REPO = RAIZ.parent
sys.path.insert(0, str(REPO / 'backend'))
from comun.seguridad import hash_clave  # noqa: E402

SERVICIOS = ['auth', 'trazabilidad', 'evidencias', 'red']
REGION = PERFIL = None
ESTADOS_VIVOS = ['CREATE_COMPLETE', 'UPDATE_COMPLETE', 'UPDATE_ROLLBACK_COMPLETE']


def aws(*args, salida_json=True):
    comando = ['aws', *map(str, args), '--region', REGION, '--no-cli-pager']
    if salida_json:
        comando += ['--output', 'json']
    if PERFIL:
        comando += ['--profile', PERFIL]
    resultado = subprocess.run(comando, check=True, capture_output=True, encoding='utf-8')
    if not salida_json:
        return resultado.stdout
    return json.loads(resultado.stdout) if resultado.stdout.strip() else None


def stack_existente(nombre):
    """Parámetros del stack, o None si no existe."""
    try:
        datos = aws('cloudformation', 'describe-stacks', '--stack-name', nombre)['Stacks'][0]
    except subprocess.CalledProcessError:
        return None
    if datos['StackStatus'] == 'ROLLBACK_COMPLETE':
        raise RuntimeError(f'La primera creación de {nombre} falló. Revisa los eventos en la consola, bórralo y reintenta:\n'
                           f'  aws cloudformation delete-stack --stack-name {nombre} --region {REGION}')
    if datos['StackStatus'] not in ESTADOS_VIVOS:
        raise RuntimeError(f"El stack {nombre} está en {datos['StackStatus']}. Espera a que termine y reintenta.")
    return {p['ParameterKey']: p['ParameterValue'] for p in datos.get('Parameters', [])}


def desplegar_stack(nombre, plantilla, parametros, iam=False):
    print(f'\n== {nombre} ({plantilla})', flush=True)
    # CloudFormation acepta hasta 51 200 bytes sin bucket: se envía la plantilla sin espacios.
    compacta = Path(tempfile.gettempdir()) / f'ecoraee-{plantilla}'
    compacta.write_text(json.dumps(json.loads((RAIZ / plantilla).read_text(encoding='utf-8')), separators=(',', ':')),
                        encoding='utf-8')
    comando = ['aws', 'cloudformation', 'deploy', '--stack-name', nombre, '--template-file', str(compacta),
               '--no-fail-on-empty-changeset', '--region', REGION, '--no-cli-pager',
               '--tags', 'Project=EcoRAEE', '--parameter-overrides', *[f'{k}={v}' for k, v in parametros.items()]]
    if iam:
        comando += ['--capabilities', 'CAPABILITY_IAM']
    if PERFIL:
        comando += ['--profile', PERFIL]
    subprocess.run(comando, check=True)
    datos = aws('cloudformation', 'describe-stacks', '--stack-name', nombre)['Stacks'][0]
    return {o['OutputKey']: o['OutputValue'] for o in datos.get('Outputs', [])}


def docker(*args, entrada=None):
    subprocess.run(['docker', *args], check=True, input=entrada, encoding='utf-8' if entrada else None)


def publicar_imagenes(core, servicios, etiqueta):
    """docker build + push a ECR. Devuelve {servicio: etiqueta}."""
    clave = aws('ecr', 'get-login-password', salida_json=False).strip()
    docker('login', '--username', 'AWS', '--password-stdin', core['Registry'], entrada=clave)
    for s in servicios:
        imagen = f"{core['Repo' + s.capitalize()]}:{etiqueta}"
        print(f'\n== Imagen {s}: {imagen}', flush=True)
        docker('build', '--platform', 'linux/amd64', '-f', str(REPO / 'backend' / s / 'Dockerfile'),
               '-t', imagen, str(REPO))
        docker('push', imagen)
    return {s: etiqueta for s in servicios}


def migrar(core, servicios_stack, clave):
    """Ejecuta la tarea única de migraciones y espera a que termine."""
    print('\n== Migraciones (tarea única de ECS)', flush=True)
    opciones = {
        'cluster': core['Cluster'], 'taskDefinition': servicios_stack['TaskMigraciones'], 'launchType': 'FARGATE',
        'networkConfiguration': {'awsvpcConfiguration': {
            'subnets': [core['AppSubnet'], core['AppSubnetB']], 'securityGroups': [core['AppSg']],
            'assignPublicIp': 'DISABLED'}},
        'overrides': {'containerOverrides': [{'name': 'migraciones', 'environment': [
            {'name': 'ECORAEE_DEMO_HASH', 'value': hash_clave(clave)}]}]},
    }
    with tempfile.TemporaryDirectory() as carpeta:
        archivo = Path(carpeta) / 'tarea.json'
        archivo.write_text(json.dumps(opciones), encoding='utf-8')
        tarea = aws('ecs', 'run-task', '--cli-input-json', f'file://{archivo}')['tasks'][0]['taskArn']
    aws('ecs', 'wait', 'tasks-stopped', '--cluster', core['Cluster'], '--tasks', tarea, salida_json=False)
    contenedor = aws('ecs', 'describe-tasks', '--cluster', core['Cluster'], '--tasks', tarea)['tasks'][0]['containers'][0]
    if contenedor.get('exitCode') != 0:
        raise RuntimeError(f"La migración falló ({contenedor.get('reason') or contenedor.get('exitCode')}). "
                           f"Revisa el log en CloudWatch: {core['LogsMigraciones']}")
    print('Migraciones correctas.')


def clave_demo(archivo):
    """Lee la clave del archivo de acceso o crea una nueva la primera vez."""
    if archivo.exists():
        for linea in archivo.read_text(encoding='utf-8').splitlines():
            if linea.startswith('Clave:'):
                return linea.split(':', 1)[1].strip()
        raise RuntimeError(f'{archivo} no tiene una línea "Clave:".')
    clave = secrets.token_urlsafe(12)
    archivo.write_text('Usuarios: admin, generador, operador, tecnico, coordinador, taller, reciclaje, '
                       f'disposicion, escuela\nClave: {clave}\n', encoding='utf-8')
    return clave


def main():
    global REGION, PERFIL
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--cuenta', required=True, help='ID de 12 dígitos de la cuenta AWS donde se despliega')
    parser.add_argument('--region', default='us-east-1')
    parser.add_argument('--profile')
    parser.add_argument('--prefijo', default='ecoraee')
    parser.add_argument('--acceso', type=Path, default=Path('Acceso-demo.txt'),
                        help='archivo donde se guarda la clave demo')
    parser.add_argument('--correo', default='', help='correo para alarmas y presupuesto')
    parser.add_argument('--presupuesto', type=int, default=130, help='USD por mes (costo estimado ~110 si queda encendido)')
    parser.add_argument('--backup-dias', type=int, default=7,
                        help='días de backups de RDS; las cuentas con plan gratuito solo aceptan 1')
    parser.add_argument('--solo', default='', help='servicios a reconstruir, separados por coma')
    parser.add_argument('--tareas', type=int, choices=[0, 1, 2, 3], help='solo cambia las tareas por servicio')
    args = parser.parse_args()
    REGION, PERFIL = args.region, args.profile

    cuenta = aws('sts', 'get-caller-identity')['Account']
    if cuenta != args.cuenta:
        sys.exit(f'La sesión de la AWS CLI es de la cuenta {cuenta}, no de {args.cuenta}. No se creó nada.\n'
                 'Inicia sesión con la cuenta correcta (aws login o --profile) y vuelve a ejecutar.')
    print(f'Cuenta {cuenta}, región {REGION}')

    nombre_core, nombre_srv, nombre_edge = (args.prefijo + s for s in ('-core', '-servicios', '-edge'))
    anterior = stack_existente(nombre_core) or {}
    srv_anterior = stack_existente(nombre_srv)
    stack_existente(nombre_edge)
    etiquetas = {s: (srv_anterior or {}).get('Tag' + s.capitalize()) for s in SERVICIOS}
    params_srv = lambda tareas: {'CoreStack': nombre_core, 'DesiredCount': tareas,
                                 **{'Tag' + s.capitalize(): etiquetas[s] for s in SERVICIOS}}

    if args.tareas is not None:  # encender o apagar sin reconstruir
        if not srv_anterior:
            sys.exit('Todavía no hay servicios desplegados.')
        desplegar_stack(nombre_srv, 'servicios.json', params_srv(args.tareas))
        print(f'Servicios con {args.tareas} tarea(s).' + (' La base RDS sigue encendida: '
              'aws rds stop-db-instance --db-instance-identifier <id> la apaga hasta 7 días.' if args.tareas == 0 else ''))
        return

    prefijo_cf = aws('ec2', 'describe-managed-prefix-lists', '--filters',
                     'Name=prefix-list-name,Values=com.amazonaws.global.cloudfront.origin-facing'
                     )['PrefixLists'][0]['PrefixListId']
    clave = clave_demo(args.acceso)
    parametros = {'CloudFrontPrefix': prefijo_cf, 'AlertEmail': args.correo,
                  'MonthlyBudget': args.presupuesto, 'BackupDias': args.backup_dias,
                  'OriginSg': anterior.get('OriginSg', '')}
    solo = [s.strip() for s in args.solo.split(',') if s.strip()]
    if any(s not in SERVICIOS for s in solo):
        sys.exit(f'--solo admite: {", ".join(SERVICIOS)}')
    reconstruir = [s for s in SERVICIOS if not etiquetas[s] or not solo or s in solo]

    try:
        # 1. Núcleo, con permiso temporal para que la migración lea el secreto maestro de RDS.
        core = desplegar_stack(nombre_core, 'infra.json', {**parametros, 'Bootstrap': 'true'}, iam=True)

        # 2. Imágenes.
        etiquetas.update(publicar_imagenes(core, reconstruir, time.strftime('%Y%m%d-%H%M%S')))

        # 3. Servicios. La primera vez se crean apagados, se migra la base y luego se encienden.
        if not srv_anterior:
            srv = desplegar_stack(nombre_srv, 'servicios.json', params_srv(0))
            migrar(core, srv, clave)
            desplegar_stack(nombre_srv, 'servicios.json', params_srv(1))
        else:
            tareas = srv_anterior.get('DesiredCount', '1')
            srv = desplegar_stack(nombre_srv, 'servicios.json', params_srv(tareas if tareas != '0' else 1))
            migrar(core, srv, clave)
    finally:
        # Se retira el permiso sobre el secreto maestro aunque algo falle.
        core = desplegar_stack(nombre_core, 'infra.json', {**parametros, 'Bootstrap': 'false'}, iam=True)

    # 4. Frontend estático y CloudFront.
    for archivo, tipo in [('index.html', 'text/html'), ('app.js', 'text/javascript'), ('style.css', 'text/css')]:
        aws('s3api', 'put-object', '--bucket', core['Frontend'], '--key', archivo,
            '--body', REPO / 'frontend' / archivo, '--content-type', tipo + '; charset=utf-8',
            '--cache-control', 'public, max-age=300')
    edge = desplegar_stack(nombre_edge, 'edge.json', {'Frontend': core['Frontend'], 'Alb': core['Alb'],
                                                      'AlbDns': core['AlbDns']})
    # CloudFront crea su grupo de seguridad para la VPC Origin: el ALB pasa a aceptar solo ese grupo.
    grupos = aws('ec2', 'describe-security-groups', '--filters', f"Name=vpc-id,Values={core['Vpc']}",
                 'Name=group-name,Values=CloudFront-VPCOrigins-Service-SG')['SecurityGroups']
    if len(grupos) == 1 and parametros['OriginSg'] != grupos[0]['GroupId']:
        desplegar_stack(nombre_core, 'infra.json',
                        {**parametros, 'Bootstrap': 'false', 'OriginSg': grupos[0]['GroupId']}, iam=True)
    print('\nURL:', edge['Url'])
    print('Imágenes:', ', '.join(f'{s}={etiquetas[s]}' for s in SERVICIOS))
    print('Usuarios y clave demo en', args.acceso)
    if args.correo:
        print('Confirma la suscripción que llegó a', args.correo, 'para recibir las alarmas.')
    print('Al terminar, apaga con --tareas 0 o borra todo (ver infrastructure/README.md).')


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.stderr or str(error))
