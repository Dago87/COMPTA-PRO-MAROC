# Contributing

Thanks for helping improve COMPTA PRO MAROC. The current scope is local management of company records for a Moroccan accounting office; it does not yet provide bookkeeping, tax calculations, or declarations.

## Before opening an issue or pull request

- Search existing issues for the same problem or proposal.
- Never include real client information, database files, backups, passwords, or session secrets. Use fictional examples.
- Keep changes focused and explain the user problem they address.
- Update the documentation when behavior, configuration, or installation changes.

## Local development

Use Python 3.10 or newer, then install the locked runtime and development dependencies:

```bash
scripts/install-linux.sh
.venv/bin/python -m pip install -r requirements-dev.txt
scripts/validate-release.sh
```

Pull requests should pass the Linux compatibility workflow and include a short summary of the change and any manual checks performed.

## Contributions and licensing

By submitting a contribution, you agree that it is provided under the repository's GPL-3.0-or-later license. Please only submit work you have the right to contribute.
