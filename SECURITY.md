# Security & Privacy Policy

## Reporting a Vulnerability

If you discover a security vulnerability in UniSup, please **do not** open a public GitHub issue with exploit details.
Instead, report it privately to the repository maintainers via GitHub Security Advisories or direct contact with the project owners.

## Security & Data Protection Design

- **Open Data First**: University and geographic datasets are sourced exclusively from public open-data registries (Parcoursup Open Data / Licence Ouverte 2.0, OpenAlex, ETER, Wikidata, GeoNames).
- **Minimal Personal Data**: Exploring universities, running the matching engine, and viewing criteria do not require an account.
- **Explicit Consent on Applications**: Student applications to institutions require explicit profile-sharing consent (`share_profile: true`), can be withdrawn at any time, and never expose student email addresses to school accounts.
- **AI Tutor Data Minimisation**: When enabled, only the user's question, optional target career, answer language, and home country code are sent to the LLM provider—never the user's name or email.
- **Automated Security Tests**: Security invariants (auth, access control, admin provisioning) are verified in `project/tests/security/`.
