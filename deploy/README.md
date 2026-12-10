# Deploy Sahaya with Docker Compose

The API image builds and serves the React site. Docker Compose runs the web API and each selected channel as separate containers. Caddy gives them one public HTTPS origin.

## Configure the server

Install Docker Engine with the Compose plugin. Check out the repo on the server and run the following commands from its root. Copy each example only if you are creating a new file.

```sh
cp deploy/.env.example .env
cp sahaya-api/.env.example sahaya-api/.env
```

The **root `.env`** configures Compose. For a public deployment, point the domain's DNS record at the server, allow inbound TCP ports 80 and 443, and set:

```dotenv
SAHAYA_SITE_ADDRESS=sahaya.example.com
SAHAYA_BIND_IP=0.0.0.0
SAHAYA_HTTP_PORT=80
SAHAYA_HTTPS_PORT=443
```

With the default values from the example, Caddy is available at [http://localhost:8080](http://localhost:8080) on the machine running Docker. Set `VITE_WHATSAPP_URL` or `VITE_INTRO_TIMEOUT_MS` in the root file if needed and rebuild the image to apply them.

If an existing host proxy handles HTTPS, set `SAHAYA_SITE_ADDRESS=http://your-public-domain`, `SAHAYA_BIND_IP=127.0.0.1`, and `SAHAYA_HTTP_PORT=8697`. Point the host proxy at `http://127.0.0.1:8697`. For all Compose commands below, use `docker compose -f compose.yaml -f deploy/compose.behind-proxy.yaml` to publish only that HTTP port. This override requires Compose 2.24.4 or newer.

The **`sahaya-api/.env`** contains backend runtime settings. Configure Gemini or Vertex AI as described in the [API guide](../sahaya-api/README.md#configure-the-api-environment), then add credentials only for the channels you intend to enable. For Vertex AI on a Google Cloud VM, the container can use the VM's attached service account through Application Default Credentials. If your ADC setup uses a credential file, bind-mount it read-only into each enabled backend container using a Compose override and point `GOOGLE_APPLICATION_CREDENTIALS` at the container path.

## Build and start

```sh
docker compose build api
docker compose up -d
docker compose ps
```

The default stack runs Caddy and the web API. Add channels by setting `COMPOSE_PROFILES=telegram,whatsapp,twilio` in the root `.env`, keeping only the channel names you want. Run `docker compose up -d` again. You can also enable a channel for one invocation with `docker compose --profile telegram up -d`. Compose enables a channel's app flag when it starts that container.

Use `docker compose logs --tail 100 api gateway` to inspect startup. After pulling an update, run the same build and up commands. Both the built website and the Python services come from the same image. Use `docker compose --profile '*' down` to stop the stack while keeping its volumes.

## Public URLs

Replace `sahaya.example.com` with your domain.

| URL | Destination |
| --- | --- |
| `https://sahaya.example.com/` | React home page, including `/assistant` and `/officer` |
| `https://sahaya.example.com/api` | Redirects to `/api/health`. API routes keep their existing paths. |
| `https://sahaya.example.com/whatsapp` | Meta webhook for verification and events |
| `https://sahaya.example.com/twilio/voice` | Twilio Voice callback |
| `wss://sahaya.example.com/twilio/media` | Twilio audio WebSocket on the same origin |

Only Caddy publishes host ports. Telegram connects out to Telegram and has no public route. A request to a disabled provider route returns HTTP 503. For Twilio, set `TWILIO_PUBLIC_BASE_URL=https://sahaya.example.com` in the backend env so signature validation uses the public origin. For Telegram on Docker use `TG_SESSION_STRING`. If you need missed-message catch-up across restarts, mount a persistent writable `sahaya.session` file with a Compose override and leave the session string empty.

Set up TURN in the backend env for public browser calls. Before opening access widely, verify a real browser call over mobile data and exercise each enabled provider's callbacks. Keep the officer console disabled until you're ready to enable staff access.

## Data and backups

The `kb_data` volume holds the knowledge records, officer audit log, and generated caches. A new volume starts with the records bundled in the image. Later image builds preserve the volume, so apply any repository changes to the seed records separately after reviewing live edits.

The `service_logs` volume retains application log files. Caddy's volumes retain certificates and configuration state. Back up the knowledge and Caddy volumes before moving servers. Document templates and fonts can be placed under [`sahaya-api/data/vision`](../sahaya-api/data/vision/README.md), which is mounted read-only into the backend containers.
