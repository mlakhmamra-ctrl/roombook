"""Print a new RSA key pair as JSON, PEM newlines escaped as "\\n" for app settings.

Used by deploy-azure.ps1; the output goes straight into Azure, never to a file.
"""

import json

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def single_line(pem):
    return pem.decode().strip().replace("\n", "\\n")


key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
private_pem = key.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
)
public_pem = key.public_key().public_bytes(
    serialization.Encoding.PEM,
    serialization.PublicFormat.SubjectPublicKeyInfo,
)
print(json.dumps({"private": single_line(private_pem), "public": single_line(public_pem)}))
