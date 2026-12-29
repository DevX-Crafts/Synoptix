# Security Policy

## Supported versions

Security fixes are developed against the default branch. No packaged stable release is currently declared by this repository.

## Reporting a vulnerability

Do not report security vulnerabilities in public issues. Use GitHub's **Report a vulnerability** function on the repository's Security tab to submit a private advisory. Include affected commit or version, impact, reproduction steps, and any relevant logs with secrets and document contents removed.

Please allow maintainers reasonable time to investigate and coordinate a fix before public disclosure. Do not include real documents, personal data, credentials, or OCR model files in a report.

## Security expectations

- Documents are sent only to the engine endpoint configured by the user.
- Never commit credentials, private documents, model weights or production data.
- Treat engine responses and uploaded files as untrusted input.
- Verify integrity and obtain user consent before downloading optional OCR models.
- Report unavailable engine states explicitly; do not silently substitute data.
