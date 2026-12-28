<p align="center">
  <img src="https://raw.githubusercontent.com/numinosumworks/branding/main/social/banner.png" alt="Numinosum Works: software with a shadow" width="100%">
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/numinosumworks/branding/main/works/rosarium-disc.svg" alt="Rosarium mandala: a rose in three rows of five petals" width="160">
</p>

# Rosarium

Small GitOps for homelabs, with encrypted secrets, built for AI agents to install, run and repair. Written in [Blood](https://blood-lang.org).

> **Status: planned.** There is no design and no code yet. [Tinctura](https://github.com/numinosumworks/tinctura), [Nekyia](https://github.com/numinosumworks/nekyia) and [Sigillum](https://github.com/numinosumworks/sigillum) are built first.

## What it will do

Your Git repository says what should run at home, and Rosarium makes the server match it. It shows what will change, applies it, checks that the apps are healthy, and goes back to the last working commit if they are not.

Passwords can live in the same repository, because they are stored encrypted and only opened when they are applied.

An agent proposes changes in a pull request, and the owner merges them. Rosarium itself enforces what that agent may do. Anything that would delete stored data waits for the owner.

## Who it is for

One person with a home server or a few machines, and an AI agent that looks after them.

## Limits

- **For homelabs only.** It is not meant for production, teams or large companies.
- **Not a copy of Flux or Argo CD.** It does less on purpose.
- **Whoever can merge can change what runs.** Protect the main branch of the repository that Rosarium follows.
- **Blood is in early pre-alpha** and changes often.

## Open questions

The design has to answer these first:

- What the first version applies to: a Kubernetes cluster such as k3s, or Docker Compose
- How it fetches from Git. The proposal is to call the normal `git` program, which needs an exception to L1
- Whether and how it supports Helm charts, which many homelab apps use
- How secrets are encrypted, where the key is kept, and how the owner recovers when that key is lost
- What it does when somebody changes something directly on the server
- What the terminal interface shows, and how an approval stays the owner's when an agent uses the same account

## Documents

| Document | What it holds |
|---|---|
| [Decisions](docs/adr/README.md) | Important choices and why they were made |
| [Rules](RULES.md) | The rules this project follows, and its exceptions |
| [AGENTS.md](AGENTS.md) | Instructions for agents working on this project |

## The name

*Rosarium* is Latin for rose garden, and several alchemical books have it as their title. Carl Jung based *The Psychology of the Transference* on the pictures in one of them, the *Rosarium philosophorum*, and wrote about the "rose-coloured blood" of the alchemists.

Such a book shows the work step by step, as your repository does here. And what is said *sub rosa*, under the rose, stays secret.

Rosarium is one of the Numinosum Works projects for homelabs, with [Tinctura](https://github.com/numinosumworks/tinctura), [Nekyia](https://github.com/numinosumworks/nekyia), [Rubedo](https://github.com/numinosumworks/rubedo), [Sigillum](https://github.com/numinosumworks/sigillum) and [Vas](https://github.com/numinosumworks/vas). Each one works on its own.

## Licence

[Apache-2.0](LICENSE)

Questions: [hello@numinosum.works](mailto:hello@numinosum.works)
