# Deployment

The public demo runs on one small server (2 GB of memory) with Docker Compose. Caddy
gets the HTTPS certificate by itself.

## First time

1. Point the domain to the server and open the ports 80 and 443.
2. Install Docker and clone this repository.
3. `cp production.env.example .env`, then fill it in. The file stays on the server.
4. Set a monthly limit for the API key in the provider's console too. The daily cap here
   is the second lock, not the only one.
5. Start it:

   ```bash
   docker compose -f compose.production.yaml up --detach --build --wait
   ```

6. Open the domain, start a demo shop and write a message.

## New version

```bash
docker compose -f compose.production.yaml restart backup   # writes a backup now
git pull
docker compose -f compose.production.yaml up --detach --build --wait
```

Migrations run before the new version starts. An agent run that the restart interrupts
continues by itself within a minute.

**Going back:** `git checkout <earlier commit>`, then the same command. Do this only when
no migration came in between; otherwise restore a backup.

## Backups

The `backup` service writes a backup when it starts and then each day, and keeps seven
days on the same server. Check that the newest one can be restored:

```bash
scripts/database/test_restore.sh
```

The demo's shops live for 24 hours and hold only invented data, so there is no copy on
another machine. A real shop would need one.

## When something is wrong

| Question | Command (each after `docker compose -f compose.production.yaml`) |
|---|---|
| Is everything running? | `ps` |
| What went wrong? | `logs --since 1h api` |
| What did today cost? | `exec database psql -U postgres resolvr -c 'TABLE daily_spend'` |
| Stop all spending now | `stop api` |

Logs hold ids, codes and counts, and no message text.
