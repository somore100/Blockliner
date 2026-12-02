# Security policy

## Supported versions

Only the latest release (see the [Releases page](https://github.com/somore100/Blockliner/releases)) gets fixes. Blockliner is in beta.

## Reporting a vulnerability

Please do not open a public issue for a security problem. Use GitHub's private reporting ("Report a vulnerability" under the repository's Security tab) if it is enabled, or email somore100@gmail.com with:

- what you found and which version,
- steps to reproduce,
- what an attacker could do with it.

This is a one-person project: expect a first reply within about a week.

## What counts

Blockliner is a desktop program that runs code you write, so running that code is not a vulnerability by itself. These do count: a project file, imported file, pasted code or workflow that makes Blockliner run something or write somewhere without you asking; an extension or the local control/MCP bridge doing more than the permissions it was given; a way to read or overwrite files outside the project.

Known and documented: extensions run as your user and are not sandboxed yet (see the README's known limitations).
