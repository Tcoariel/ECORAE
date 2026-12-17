"""Guardado de evidencias: S3 en la nube, carpeta local en desarrollo."""
import os
from pathlib import Path

BUCKET = os.getenv('ECORAEE_EVIDENCE_BUCKET')
CARPETA = Path(os.getenv('ECORAEE_EVIDENCE_DIR') or Path(__file__).resolve().parents[1] / 'data' / 'evidencias')


def _s3():
    import boto3
    from botocore.config import Config
    return boto3.client('s3', region_name=os.environ['AWS_REGION'], config=Config(signature_version='s3v4'))


def guardar(evidencia_id, datos, tipo):
    if BUCKET:
        _s3().put_object(Bucket=BUCKET, Key=f'evidencias/{evidencia_id}', Body=datos, ContentType=tipo,
                         ServerSideEncryption='AES256')
    else:
        CARPETA.mkdir(parents=True, exist_ok=True)
        (CARPETA / str(evidencia_id)).write_bytes(datos)


def borrar(evidencia_id):
    if BUCKET:
        _s3().delete_object(Bucket=BUCKET, Key=f'evidencias/{evidencia_id}')
    else:
        (CARPETA / str(evidencia_id)).unlink(missing_ok=True)


def enlace(evidencia_id, tipo):
    """En la nube devuelve un enlace firmado de 2 minutos para mostrar la imagen en la página."""
    return _s3().generate_presigned_url('get_object', ExpiresIn=120, Params={
        'Bucket': BUCKET, 'Key': f'evidencias/{evidencia_id}',
        'ResponseContentType': tipo, 'ResponseContentDisposition': 'inline',
    })


def ruta_local(evidencia_id):
    return CARPETA / str(evidencia_id)
