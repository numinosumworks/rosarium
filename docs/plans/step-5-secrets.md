# Step 5: secrets with both keys

Follows the design, "Secrets". Built before step 6, so its commands came with that step.

- [x] Open and make `age` files with X25519, in `src/age.blood`. Test: `tools/age-test.py` with the official files and the original `age`
- [x] The server's own key and the public recovery key, in `src/secret.blood`. No secret is encrypted before there is a recovery key
- [x] A new server opens everything with the repository and the recovery key
- [x] `secret`, `secret --ask` and `recovery-key [--restore | --replace]`. The private half of the recovery key is made in the owner's command, and the service never gets it, except with `--restore`
- [x] An opened value is in no answer, log, report, difference or file. Test: `tools/agent-test.py --sudo`
