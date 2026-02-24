Container build and runtime configuration.
Use Dockerfile.api and Dockerfile.relay for images.

Local dev compose:

```bash
docker compose -f deploy/docker/docker-compose.local.yml up --build
docker compose -f deploy/docker/docker-compose.local.yml down
```
