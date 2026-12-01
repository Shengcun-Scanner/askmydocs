# Security policy

## Reporting a vulnerability

Please do not report security vulnerabilities in public issues. Contact the
repository maintainers privately through GitHub's security advisory feature.
Include a concise description, impact, and reproduction details where safe.
Do not include real user documents, credentials, or personal data.

## Supported versions

Security fixes are applied to the latest maintained version on the default
branch. This project is under active development and does not yet publish
versioned releases.

## Deployment notes

- Replace the example JWT signing key and database password before deployment.
- Keep `.env` and provider credentials out of version control and logs.
- Restrict CORS origins, database/network access, upload size, and service
  exposure to the minimum needed.
- Do not expose Ollama or Redis publicly without appropriate access controls.
