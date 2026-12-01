import base64

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


def b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


private_key = ec.generate_private_key(ec.SECP256R1())
private_pem = private_key.private_bytes(
    Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
)
public_raw = private_key.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)

with open("vapid_private.pem", "wb") as key_file:
    key_file.write(private_pem)
with open("vapid_public_key.txt", "w", encoding="utf-8") as key_file:
    key_file.write(b64url(public_raw))

print("Clés créées : vapid_private.pem et vapid_public_key.txt")
print("Garde la clé privée secrète et hors de GitHub.")
