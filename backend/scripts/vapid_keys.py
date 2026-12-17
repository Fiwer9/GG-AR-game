"""Generate a VAPID pair locally. Keep the private key in the server environment."""
import base64

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


def encode(data):
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


if __name__ == "__main__":
    key = ec.generate_private_key(ec.SECP256R1())
    print("VAPID_PRIVATE_KEY=" + encode(key.private_numbers().private_value.to_bytes(32, "big")))
    print("VAPID_PUBLIC_KEY=" + encode(key.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)))
