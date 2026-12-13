"""Provision a fresh EcoRAEE environment with AWS CLI v2 and a SQLite snapshot."""
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import shlex
import subprocess
import sys
import tempfile
import time

from pack_release import release

ROOT = Path(__file__).resolve().parent


def aws(*args):
    command = ['aws', *map(str, args), '--region', REGION, '--output', 'json', '--no-cli-pager']
    if PROFILE:
        command.extend(['--profile', PROFILE])
    result = subprocess.run(command, check=True, capture_output=True, encoding='utf-8')
    return json.loads(result.stdout) if result.stdout.strip() else None


def stack(name, template, parameters, iam=False):
    cmd = ['cloudformation', 'deploy', '--stack-name', name, '--template-file', ROOT / template,
           '--no-fail-on-empty-changeset', '--parameter-overrides']
    cmd.extend(f'{key}={value}' for key, value in parameters.items())
    if iam:
        cmd.extend(['--capabilities', 'CAPABILITY_IAM'])
    command = ['aws', *map(str, cmd), '--region', REGION, '--no-cli-pager']
    if PROFILE:
        command.extend(['--profile', PROFILE])
    subprocess.run(command, check=True)
    result = aws('cloudformation', 'describe-stacks', '--stack-name', name)
    return {row['OutputKey']: row['OutputValue'] for row in result['Stacks'][0]['Outputs']}


def online(instance):
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        rows = aws('ssm', 'describe-instance-information', '--filters',
                   f'Key=InstanceIds,Values={instance}')['InstanceInformationList']
        if rows and rows[0]['PingStatus'] == 'Online':
            return
        time.sleep(10)
    raise RuntimeError('EC2 no se registró en Systems Manager.')


def run_ssm(instance, commands, name, temp):
    options = {'InstanceIds':[instance], 'DocumentName':'AWS-RunShellScript', 'Comment':name,
               'Parameters':{'commands':commands,'executionTimeout':['900']}}
    input_file = temp / 'command.json'
    input_file.write_text(json.dumps(options), encoding='utf-8')
    command_id = aws('ssm','send-command','--cli-input-json',f'file://{input_file}')['Command']['CommandId']
    input_file.unlink()
    deadline = time.monotonic() + 960
    while time.monotonic() < deadline:
        try:
            state = aws('ssm','get-command-invocation','--command-id',command_id,'--instance-id',instance)
        except subprocess.CalledProcessError as error:
            if 'InvocationDoesNotExist' not in error.stderr:
                raise
        else:
            if state['Status'] == 'Success':
                print(state.get('StandardOutputContent', '').strip())
                return
            if state['Status'] in ('Cancelled','TimedOut','Failed','Cancelling'):
                raise RuntimeError(f"{name}: {state['Status']}\n{state.get('StandardErrorContent','')}")
        time.sleep(8)
    raise RuntimeError(f'SSM excedió el tiempo: {command_id}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--region',default='us-east-1')
    parser.add_argument('--profile')
    parser.add_argument('--prefijo', default='ecoraee')
    parser.add_argument('--sqlite', type=Path, required=True)
    parser.add_argument('--acceso', type=Path, required=True)
    args = parser.parse_args()
    global REGION, PROFILE
    REGION, PROFILE = args.region, args.profile

    aws('sts', 'get-caller-identity')
    core_name, edge_name = args.prefijo + '-core', args.prefijo + '-edge'
    previous = aws('cloudformation','list-stacks','--stack-status-filter',
                   'CREATE_IN_PROGRESS','CREATE_COMPLETE','UPDATE_IN_PROGRESS','UPDATE_COMPLETE',
                   'ROLLBACK_COMPLETE','UPDATE_ROLLBACK_COMPLETE')['StackSummaries']
    if any(row['StackName'] in (core_name,edge_name) for row in previous):
        raise RuntimeError('Elige un prefijo nuevo. Este comando inicializa un entorno independiente.')
    prefix = aws('ec2','describe-managed-prefix-lists','--filters',
                 'Name=prefix-list-name,Values=com.amazonaws.global.cloudfront.origin-facing')['PrefixLists'][0]['PrefixListId']
    password = secrets.token_urlsafe(32)
    with args.acceso.open('x', encoding='utf-8') as file:
        file.write('Usuario: equipo\nContraseña: '+password+'\n')
    digest = hashlib.sha256(('equipo:'+password).encode()).hexdigest()
    with tempfile.TemporaryDirectory() as temp_name:
        temp = Path(temp_name)
        migration = temp/'migration.json'
        subprocess.run([sys.executable,ROOT/'snapshot.py',args.sqlite,migration],check=True)
        core_params = {'CloudFrontPrefix':prefix, 'Bootstrap':'true'}
        core = stack(core_name,'infra.json',core_params,iam=True)
        online(core['Instance'])
        run_ssm(core['Instance'], [(ROOT/'dependencies.sh').read_text()], 'EcoRAEE runtime dependencies', temp)
        environment = {
            'AWS_REGION':REGION, 'ECORAEE_DB_HOST':core['DbHost'], 'ECORAEE_EVIDENCE_BUCKET':core['Evidence'],
            'ECORAEE_AUTH_SHA256':digest,
            'ECORAEE_BOOTSTRAP_SECRET':'{{resolve:secretsmanager:'+core['DbSecret']+':SecretString}}',
        }
        exports = 'export ' + ' '.join(f'{key}={shlex.quote(value)}' for key,value in environment.items())
        commands = ['set -euo pipefail','umask 077',
                    f"printf %s '{release(migration)}' | base64 -d | tar -xz -C /opt/ecoraee",
                    exports,'bash /opt/ecoraee/install.sh']
        run_ssm(core['Instance'], ['\n'.join(commands)], 'EcoRAEE application and SQLite migration', temp)
        stack(core_name, 'infra.json', {**core_params, 'Bootstrap':'false'}, iam=True)

    for file, mime in [('index.html','text/html'),('app.js','text/javascript'),('style.css','text/css'),('docs.html','text/html')]:
        aws('s3api','put-object','--bucket',core['Frontend'],'--key',file,'--body',ROOT/'app'/'dist'/file,
            '--content-type',mime+'; charset=utf-8','--cache-control','public, max-age=300')
    edge = stack(edge_name,'edge.json', {k:core[k] for k in ('Instance','Frontend','ApiDns')})
    groups = aws('ec2','describe-security-groups','--filters',
                 f"Name=vpc-id,Values={core['Vpc']}",'Name=group-name,Values=CloudFront-VPCOrigins-Service-SG')['SecurityGroups']
    if len(groups) == 1:
        stack(core_name,'infra.json',{**core_params,'Bootstrap':'false','OriginSg':groups[0]['GroupId']},iam=True)
    print(edge['Url'])


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.stderr or str(error))

