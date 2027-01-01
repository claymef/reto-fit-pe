import base64

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Genera claves VAPID y las imprime para guardarlas en el entorno seguro."

    def handle(self, *args, **options):
        private_key = ec.generate_private_key(ec.SECP256R1())
        private_der = private_key.private_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        public_bytes = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.X962,
            format=serialization.PublicFormat.UncompressedPoint,
        )
        private_value = base64.urlsafe_b64encode(private_der).decode("ascii").rstrip("=")
        public_value = base64.urlsafe_b64encode(public_bytes).decode("ascii").rstrip("=")
        self.stdout.write(f"VAPID_PUBLIC_KEY={public_value}")
        self.stdout.write(f"VAPID_PRIVATE_KEY={private_value}")
        self.stdout.write("VAPID_SUBJECT=mailto:admin@example.com")
        self.stdout.write(
            self.style.WARNING(
                "Copia las claves a variables seguras; no las guardes en el repositorio."
            )
        )
