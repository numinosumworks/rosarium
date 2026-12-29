# Step 1: throwaway test

**Question:** can a small Blood program fetch with `git`, apply 50 objects to a real k3s with a preview, and open a file that the original `age` encrypted?

## Decisions

- The program is in `proof/`, outside the product, and stays there until the owner removes it.
- It reads files with `git cat-file` out of a bare copy, so nothing of the repository is on the disk as a file.
- It talks to the interface of Kubernetes with `http.tls` and an account token, as Nekyia does, and sends each file as an `apply-patch+yaml`.
- `age` is written from its specification with `std.crypto`: X25519, HKDF, HMAC and ChaCha20-Poly1305.

## Tasks

- [x] `age`: the code. The official test files come in step 5
- [x] The program, and `proof/run.py` that makes the repository, the key and the account
- [x] The run on GitHub with k3s, x86-64 and arm64
- [x] `docs/proof.md`

## End check

`sudo python3 proof/run.py target/proof AGE` prints `PASS`: the preview changes nothing, 50 objects are applied, applying them again changes no `resourceVersion`, and the opened secret is in the cluster.
