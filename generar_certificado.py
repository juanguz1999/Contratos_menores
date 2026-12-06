"""
Genera el certificado HTTPS autofirmado del aplicativo para un servidor
nuevo (p. ej. al publicarlo en IIS en otra IP).

Crea en la carpeta de salida (por defecto certs_nuevo/, para no pisar el
certificado que está en uso):
- servidor.crt y servidor.key: los usan los puertos de firma (8001+) y run.py.
- servidor.cer: el que se instala en las PC como raíz de confianza
  (certs/instalar_certificado.bat).
- servidor.pfx: para importarlo en IIS (binding https), con la clave indicada.

Uso:
  .venv\\Scripts\\python.exe generar_certificado.py --ip 198.151.0.223 --dns NOMBRE-SERVIDOR --clave <clave-pfx>
"""

import argparse
import ipaddress
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import BestAvailableEncryption, pkcs12
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID


def main() -> None:
    parser = argparse.ArgumentParser(description="Certificado HTTPS autofirmado de Contratos Menores.")
    parser.add_argument("--ip", action="append", default=[], help="IP del servidor (se puede repetir).")
    parser.add_argument("--dns", action="append", default=[], help="Nombre del servidor (se puede repetir).")
    parser.add_argument("--clave", required=True, help="Clave del .pfx para IIS.")
    parser.add_argument("--salida", default="certs_nuevo", help="Carpeta de salida.")
    args = parser.parse_args()
    if not args.ip and not args.dns:
        parser.error("Indique al menos una --ip o un --dns.")

    nombres = [*args.dns, "localhost"]
    ips = [*args.ip, "127.0.0.1"]
    principal = args.dns[0] if args.dns else args.ip[0]

    clave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    sujeto = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, principal),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "AMSAC - Contratos Menores"),
    ])
    ahora = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder().subject_name(sujeto).issuer_name(sujeto).public_key(clave.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(ahora - timedelta(days=1)).not_valid_after(ahora + timedelta(days=825))
        .add_extension(x509.SubjectAlternativeName(
            [x509.DNSName(n) for n in nombres] + [x509.IPAddress(ipaddress.ip_address(i)) for i in ips]
        ), critical=False)
        # Raíz de sí mismo: se instala en las PC como entidad de confianza.
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .sign(clave, hashes.SHA256())
    )

    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)
    (salida / "servidor.key").write_bytes(clave.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()))
    (salida / "servidor.crt").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    (salida / "servidor.cer").write_bytes(cert.public_bytes(serialization.Encoding.DER))
    (salida / "servidor.pfx").write_bytes(pkcs12.serialize_key_and_certificates(
        b"Contratos Menores AMSAC", clave, cert, None, BestAvailableEncryption(args.clave.encode())))
    print(f"Certificado para {', '.join(nombres + ips)} en {salida.resolve()}")


if __name__ == "__main__":
    main()
