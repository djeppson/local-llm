# Tech Brief: PQC Readiness Assessment

## Context

NIST finalized FIPS 203/204/205 in 2024. Federal deadline: **2030** (KEM), **2031** (signatures). Non-federal orgs interfacing with the federal government, or operating in regulated sectors, should treat these as hard dates. We need a current-state inventory and a gap analysis before committing to a migration plan.

## Target Standards

| FIPS | Scheme             | Replaces                                                | Typical use                            |
| ---- | ------------------ | ------------------------------------------------------- | -------------------------------------- |
| 203  | ML-KEM (Kyber)     | X25519 / ECDH KEMs                                      | TLS key exchange, KMS envelope keys    |
| 204  | ML-DSA (Dilithium) | ECDSA / RSA-PSS                                         | Document signing, code signing, S/MIME |
| 205  | SLH-DSA (SPHINCS+) | ECDSA (when sig size matters less than security margin) | Long-lived certs, firmware signing     |

Prefer **hybrid KEM** (classical + ML-KEM, combined via HKDF per NIST's construction) over PQC-only until interoperability is stable.

## Assessment Tasks

### 1. Inventory

- Enumerate every crypto primitive in use: TLS stacks, SSH, KMS calls, JWT/SAML signing, DB TDE, container image signing, API auth tokens, HSM-backed keys, embedded/firmware crypto.
- For each, record: algorithm, key size, library/vendor, where keys are stored, rotation cadence, and which services consume them.
- Flag anything that hardcodes key sizes, buffer lengths, or certificate sizes (PQC public keys and ciphertexts are 5–40× larger than classical equivalents).

### 2. Dependency & Tooling Audit

- Which TLS/libreSSL/OpenSSL/AWS-LC/BoringSSL versions? Do they support PQC key-exchange extensions?
- HSM / KMS: does the hardware or API already expose ML-KEM / ML-DSA operations? If not, is there a vendor roadmap?
- Any homegrown crypto (custom MACs, ad-hoc key derivation, embedded firmware)? Flag as highest risk.
- CI/CD: do build pipelines pin library versions? Will a library upgrade to a PQC-capable release break ABI or cert chains?

### 3. Operational Constraints

- Max allowed key/ciphertext size in our wire protocols, storage schemas, and API contracts. (ML-KEM-768 pk ≈ 1184 B, ct ≈ 1088 B. ML-DSA-65 sig ≈ 3293 B.)
- Latency budget: ML-KEM keygen is ~µs, sign is ~1–5 ms. Confirm this fits in our hot paths.
- Key storage: secret-key size for ML-KEM is larger than the public key. Does our KMS/HSM schema accommodate this?

### 4. Pitfalls to Verify

- **Hybrid composition**: we are NOT allowed to just OR two shared secrets. Confirm the spec uses KEM composite (extract-then-derive) or NIST's documented hybrid construction.
- **Protocol negotiation**: TLS 1.3 needs `key_share` + `supported_groups` extension support for PQC. SSH needs `kex` extension. Confirm our
