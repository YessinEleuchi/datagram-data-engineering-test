## Secure credential management

**Decision:** Database credentials are supplied at runtime,
without hardcoded password defaults in Docker Compose.

Local credentials are stored in an untracked .env file.
CI database credentials are randomly generated for each
GitHub Actions execution and masked in workflow logs.

Docker Hub authentication is managed through GitHub Actions
secrets.

**Rejected alternative:** Hardcoded credentials in Docker
Compose or shared static passwords in CI workflows.

**Reason:** Prevent credential exposure in source control,
enforce explicit configuration, and isolate CI environments
from local and production environments.
