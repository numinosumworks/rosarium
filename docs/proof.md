# Throwaway test

29 December 2026. Can a small Blood program fetch a repository with `git`, apply 50 objects to a real k3s with a preview, and open a file that the original `age` encrypted? **Yes.** The first approach passed on both processors.

The program and its test are in [`proof/`](../proof/), outside the product. The owner can delete the folder and `.github/workflows/proof.yml`.

## Results

[Run 52542604809](https://github.com/numinosumworks/rosarium/actions/runs/52542604809) on GitHub's machines: Ubuntu 24.04, Blood 0.0.26, k3s 1.37.4, `age` 1.4.0.

| Test | x86-64 and arm64 |
|---|---|
| Fetch with `git` and read 50 files without putting them on the disk | Passed |
| Preview of the namespace | 201, and nothing was made |
| Apply 50 objects | All answered 200 or 201 |
| Apply them again | Nothing changed, except the namespace and the app, which the cluster was still starting |
| Apply everything a third time, after a preview of everything | No object got a new version |
| Open a secret that `age` encrypted | The SHA-256 is the same, and the cluster has the right value |
| Time for one preview and two rounds of applying | 3.0 s and 2.9 s |

## What we learned

- **An object cannot be previewed when its namespace is not there yet.** The cluster answers 404. The product must check such an object in another way before it applies anything.
- **Since version 1.4, `age` calls X25519 keys "legacy".** It makes keys that also resist future quantum computers by default, warns when somebody uses X25519, and advises to encrypt old files again. Somebody who copies an encrypted repository today could open it when such computers exist. Blood 0.0.26 has no ML-KEM, which the new keys need. The assignment asks for X25519, so Rosarium uses it. [Decision 0006](adr/0006-x25519-keys-for-now.md) proposes what to do about it.

## What it does not show

- The repository was local. `ssh` and `https` were not used.
- The account had every right in the cluster.
