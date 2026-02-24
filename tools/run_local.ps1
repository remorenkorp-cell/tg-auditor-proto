param(
  [Parameter(Mandatory = $true)]
  [ValidateSet("up", "down", "restart", "logs")]
  [string]$Command
)

$ComposeFile = "deploy/docker/docker-compose.local.yml"

function Up {
  docker compose -f $ComposeFile up --build -d
  docker compose -f $ComposeFile wait
  python tools/env_check.py
  python tools/smoke_test.py
}

function Down {
  docker compose -f $ComposeFile down
}

function Logs {
  docker compose -f $ComposeFile logs -f ru_api relay
}

switch ($Command) {
  "up" { Up }
  "down" { Down }
  "restart" { Down; Up }
  "logs" { Logs }
}
