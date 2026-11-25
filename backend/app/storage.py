"""Stockage local des fichiers (images d'origine, masques), adressé par SHA256.

Garanties :
- un fichier est identifié par l'empreinte de son contenu : deux envois identiques partagent
  le même fichier ;
- écriture atomique (fichier temporaire puis renommage) : jamais de fichier à moitié écrit ;
- un fichier existant n'est JAMAIS écrasé : s'il existe, son contenu est revérifié ; s'il
  diffère de son nom (corruption), une erreur est levée et rien n'est modifié ;
- les chemins enregistrés en base sont relatifs au dossier racine et vérifiés à la lecture
  (aucune sortie du dossier possible).
"""

import hashlib
import os
import tempfile
from pathlib import Path

KINDS = {"images", "masks"}


class StorageError(RuntimeError):
    """Problème d'intégrité ou d'accès au stockage."""


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_path(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


class LocalStorage:
    def __init__(self, root):
        self.root = Path(root).resolve()

    def ensure(self):
        for kind in KINDS:
            (self.root / kind).mkdir(parents=True, exist_ok=True)

    @staticmethod
    def relative_path(kind, sha256, extension):
        if kind not in KINDS:
            raise ValueError(f"type de fichier inconnu : {kind}")
        if len(sha256) != 64 or any(c not in "0123456789abcdef" for c in sha256):
            raise ValueError("empreinte SHA256 invalide")
        ext = extension.lower().lstrip(".")
        if not ext.isalnum():
            raise ValueError("extension invalide")
        return f"{kind}/{sha256[:2]}/{sha256}.{ext}"

    def resolve(self, relative):
        """Chemin absolu d'un chemin relatif enregistré, sans sortie du dossier racine."""
        path = (self.root / relative).resolve()
        if path != self.root and self.root not in path.parents:
            raise StorageError("chemin de stockage hors du dossier racine")
        return path

    def put(self, kind, data, extension):
        """Enregistre ``data`` ; retourne (chemin relatif, sha256, créé?)."""
        digest = sha256_bytes(data)
        relative = self.relative_path(kind, digest, extension)
        target = self.resolve(relative)
        if target.exists():
            if sha256_path(target) != digest:
                raise StorageError(
                    f"fichier existant corrompu : {relative} (non modifié)"
                )
            return relative, digest, False
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".tmp-", suffix=".part")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            try:
                os.link(tmp, target)  # échoue si le fichier est apparu entre-temps
            except FileExistsError:
                if sha256_path(target) != digest:
                    raise StorageError(
                        f"fichier existant corrompu : {relative} (non modifié)"
                    )
                return relative, digest, False
            except OSError:
                if target.exists():
                    raise StorageError(
                        f"fichier apparu pendant l'écriture : {relative}"
                    )
                os.replace(tmp, target)
                tmp = None
            return relative, digest, True
        finally:
            if tmp is not None and os.path.exists(tmp):
                os.remove(tmp)

    def read(self, relative, expected_sha256=None):
        path = self.resolve(relative)
        if not path.is_file():
            raise StorageError(f"fichier absent du stockage : {relative}")
        data = path.read_bytes()
        if expected_sha256 and sha256_bytes(data) != expected_sha256:
            raise StorageError(f"contenu inattendu pour {relative}")
        return data
