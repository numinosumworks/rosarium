<p align="center">
  <img src="https://raw.githubusercontent.com/numinosumworks/branding/main/social/banner.png" alt="Numinosum Works: software with a shadow" width="100%">
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/numinosumworks/branding/main/works/rosarium-disc.svg" alt="Rosarium mandala: a rose in three rows of five petals" width="160">
</p>

# Rosarium

Small GitOps for homelabs, with encrypted secrets, built for AI agents to install, run and repair. Written in [Blood](https://blood-lang.org).

> **Status: being built.** The first version is written and being tested. There is no release yet. [The progress file](docs/plans/progress.md) says what was tested, and with which result.

## What it does

Your Git repository says what should run at home, and Rosarium makes your Kubernetes cluster match it. It checks each change with the cluster first, applies it, and looks whether the apps work. An app that does not work goes back to its last working files by itself.

Passwords can live in the same repository, because they are stored encrypted and only opened when they are applied.

An agent proposes changes in a pull request, and you merge them. Rosarium itself enforces what that agent may do. Deleting stored data, deleting many things at once and taking over things that something else made wait for you.

It is made for [k3s](https://k3s.io) 1.37, on Debian 12 and 13 and Ubuntu 24.04 and 26.04, on x86-64 and arm64.

## Installing it

There is no release yet, so this does not work today. After the first release, on the server with k3s:

```sh
sudo apt install git openssh-client
curl -fsSLO https://github.com/numinosumworks/rosarium/releases/latest/download/install.sh
sudo sh install.sh
sudo rosarium connect
sudo rosarium recovery-key
sudo rosarium follow git@github.com:NAME/REPOSITORY.git main
```

`install.sh` checks the signature before it runs anything. `connect` and `follow` show first what they will do. **Keep the recovery key somewhere else than on the server:** without it, a broken server means that every secret in the repository is lost.

Your agent then works as a user in the group `rosarium`, without `sudo`, and needs [the operator skill](skills/rosarium-operator/SKILL.md). Each app is a folder `apps/NAME/` with plain Kubernetes files. `rosarium doctor --check-files FOLDER` says whether Rosarium can use the files you have.

## Who it is for

One person with a small Kubernetes cluster, such as k3s, and an AI agent that looks after it.

## Limits

- **For homelabs only.** It is not meant for production, teams or large companies.
- **Not a copy of Flux or Argo CD.** It does less on purpose.
- **Kubernetes only.** A server with only Docker is not supported yet.
- **Plain files only.** Helm charts must be turned into files first, for example with `helm template`.
- **Going back does not undo a change to a database.** The data of an app is not in Git.
- **Blood's encryption is not audited.** Keep the repository private when it holds encrypted secrets.
- **Whoever can merge can change what runs.** Protect the main branch of the repository that Rosarium follows, and give your agent its own GitHub login without the right to merge.
- **Blood is in early pre-alpha** and changes often.

## Documents

| Document | What it holds |
|---|---|
| [Design](docs/design.md) | What Rosarium does, how it works and when it is done |
| [Tools](docs/tools.md) | Every command, for agents and for the owner |
| [Error codes](docs/errors.md) | What each one means and what to do |
| [Decisions](docs/adr/README.md) | Important choices and why they were made |
| [Rules](RULES.md) | The rules this project follows, and its exceptions |
| [AGENTS.md](AGENTS.md) | Instructions for agents working on this project |

## The name

*Rosarium* is Latin for rose garden, and several alchemical books have it as their title. Carl Jung based *The Psychology of the Transference* on the pictures in one of them, the *Rosarium philosophorum*, and wrote about the "rose-coloured blood" of the alchemists.

Such a book shows the work step by step, as your repository does here. And what is said *sub rosa*, under the rose, stays secret.

Rosarium is one of the Numinosum Works projects for homelabs, with [Tinctura](https://github.com/numinosumworks/tinctura), [Nekyia](https://github.com/numinosumworks/nekyia), [Sigillum](https://github.com/numinosumworks/sigillum), [Vas](https://github.com/numinosumworks/vas), [Circulatio](https://github.com/numinosumworks/circulatio) and [Draconis](https://github.com/numinosumworks/draconis). Each one works on its own.

## Licence

[Apache-2.0](LICENSE)

Questions: [hello@numinosum.works](mailto:hello@numinosum.works)
