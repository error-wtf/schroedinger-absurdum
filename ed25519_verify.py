"""Verify publisher signatures with cryptography or the bundled Android OpenSSL.

This never signs or handles a secret key. Android uses the Chaquopy OpenSSL
library, not its platform BoringSSL provider or a handwritten EdDSA algorithm.
"""
import base64
import binascii
import hashlib
import sys

# RFC 8410: Ed25519 SubjectPublicKeyInfo, algorithm parameters absent.
SPKI = bytes.fromhex('302a300506032b6570032100')


def raw_key(pem):
    lines = pem.splitlines()
    if len(lines) != 3 or lines[0] != b'-----BEGIN PUBLIC KEY-----' or lines[-1] != b'-----END PUBLIC KEY-----':
        raise ValueError('Expected an Ed25519 public key in canonical PEM form.')
    try:
        der = base64.b64decode(lines[1], validate=True)
    except binascii.Error as exc:
        raise ValueError('Invalid public key encoding.') from exc
    if len(der) != len(SPKI) + 32 or not der.startswith(SPKI):
        raise ValueError('Expected a 32-byte Ed25519 public key.')
    return der[len(SPKI):]


def fingerprint(pem):
    return hashlib.sha256(raw_key(pem)).hexdigest()


def verify(data, signature, pem):
    if len(signature) != 64:
        raise ValueError('Invalid Ed25519 signature size.')
    key = raw_key(pem)
    if sys.platform == 'android' or hasattr(sys, 'getandroidapilevel'):
        if not verify_openssl(data, signature, key):
            raise ValueError('Manifest signature does not match the trusted key.')
    else:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        try:
            Ed25519PublicKey.from_public_bytes(key).verify(signature, data)
        except InvalidSignature as exc:
            raise ValueError('Manifest signature does not match the trusted key.') from exc
    return hashlib.sha256(key).hexdigest()


def verify_openssl(data, signature, raw, library='libcrypto_python.so'):
    import ctypes as c
    if len(raw) != 32 or len(signature) != 64:
        return False
    try:
        lib = c.CDLL(library)
        declarations = (
            ('OBJ_sn2nid', [c.c_char_p], c.c_int),
            ('EVP_PKEY_new_raw_public_key', [c.c_int, c.c_void_p, c.c_char_p, c.c_size_t], c.c_void_p),
            ('EVP_PKEY_free', [c.c_void_p], None),
            ('EVP_MD_CTX_new', [], c.c_void_p), ('EVP_MD_CTX_free', [c.c_void_p], None),
            ('EVP_DigestVerifyInit', [c.c_void_p, c.c_void_p, c.c_void_p, c.c_void_p, c.c_void_p], c.c_int),
            ('EVP_DigestVerify', [c.c_void_p, c.c_char_p, c.c_size_t, c.c_char_p, c.c_size_t], c.c_int),
        )
        for name, args, rest in declarations:
            function = getattr(lib, name)
            function.argtypes = args
            function.restype = rest
    except (OSError, AttributeError) as exc:
        raise ValueError('Bundled Ed25519 provider not available on this build.') from exc
    algorithm = lib.OBJ_sn2nid(b'ED25519')
    if algorithm <= 0:
        raise ValueError('Bundled library does not support Ed25519.')
    key = lib.EVP_PKEY_new_raw_public_key(algorithm, None, raw, len(raw))
    if not key:
        return False
    try:
        context = lib.EVP_MD_CTX_new()
        if not context:
            return False
        try:
            return (lib.EVP_DigestVerifyInit(context, None, None, None, key) == 1
                    and lib.EVP_DigestVerify(context, signature, len(signature), data, len(data)) == 1)
        finally:
            lib.EVP_MD_CTX_free(context)
    finally:
        lib.EVP_PKEY_free(key)
