# 0007. A field that a file names is Rosarium's, and any other field is not

- **Status:** Proposed
- **Date:** 2026-12-29

## Context

The [agreement between the works](https://github.com/numinosumworks/.github/blob/main/blood/compatibility.md) (L8) says that Rosarium leaves fields alone that another program owns. The design says that Rosarium puts back what was changed by hand. Both speak about the same object, and the cluster cannot say for certain whether a program or a person wrote a field. It only knows the name of the program that sent it.

## Decision

- **A field that a file names is Rosarium's.** It is put back, whoever changed it. After three times in an hour, Rosarium leaves the object alone and names the other program.
- **A field that no file names stays,** when another program wrote it. This includes every `status`.
- **Fields that people added with `kubectl` are removed,** although no file names them, because that is a change by hand. The time of `kubectl rollout restart` stays.

## Options considered

| Option | Good | Bad |
|---|---|---|
| As above | Fits both documents in every case that we know | Other tools for people, such as k9s, count as programs |
| Never take a field back from another program | Follows the agreement by the letter | A change by hand with another tool would stay, against the design |
| Remove every field that no file names | The cluster is exactly like the files | Breaks what Nekyia, Vas and the cluster itself write |

## Consequences

- When a program should decide a value, such as the number of copies, the file must not name it.
