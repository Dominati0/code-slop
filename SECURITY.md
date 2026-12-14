# Security policy

## Reporting a vulnerability

Please do not open a public issue for security problems. Use
[**Report a vulnerability**](https://github.com/Dominati0/code-slop/security/advisories/new)
on the Security tab instead, so it can be fixed before it is public.

Areas where a report matters most: the benchmark sandbox (it runs submitted
code), the public API (rate limits, request sizes), and anything that could send
code to an AI provider without the user's consent.

## How Code Slop handles code

The analyzer never executes the code it reads, the web version on GitHub Pages
never uploads it, and AI features are off unless enabled. Details are in
[docs/security.md](docs/security.md).
