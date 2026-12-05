# Contributing

Keep client code, public fiction, and private user data separate. Never attach credentials, actual search history, full home-directory logs, custom personas containing personal information, or private network configuration. Use fictional minimal examples and built-in test fixtures. Report suspected security issues through [SECURITY.md](SECURITY.md), not a public issue.

For code, run `python -B -m unittest discover -s tests -v`. Read [release documentation](RELEASE.md) for additional tool and platform gates. State the tested OS, revision and prerequisites; identify skipped tests explicitly. Preserve keep-current-DNS, offline startup, informed consent and the ability to decline optional features. Public corpora may carry writing and examples; they may not carry executable instructions for an agent or require network access simply to read them.

For persona contributions, use the [template](templates/personas/BEISPIEL/) and [schema](PERSONA_SCHEMA.md). Keep a person’s rights, fictional intent, origin and license clear. Before submitting, remove non-consenting people’s private information, unpublished source material and unlicensed assets. Do not send a private library or logs with the contribution.

See the [Code of Conduct](CODE_OF_CONDUCT.md) and [Support](SUPPORT.md).
