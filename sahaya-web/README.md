# Sahaya Web

The React website includes the landing page and Sahaya Assistant. The assistant uses the web API for chat, browser calls, and document tools.

## Start in development

Install Node.js and pnpm. Start the web API in a separate terminal using the [API setup guide](../sahaya-api/README.md#run-locally). The default API address is `http://127.0.0.1:7861`.

From `sahaya-web` in PowerShell, run:

```powershell
pnpm.cmd install
pnpm.cmd dev
```

Use `pnpm` in place of `pnpm.cmd` on macOS or Linux. Open the [landing page](http://localhost:5173/) or go straight to [Sahaya Assistant](http://localhost:5173/assistant).

## Configure the web environment

The defaults work for local development. To override either setting, copy [`.env.example`](.env.example) to `.env.local` in `sahaya-web` if that file does not already exist.

| Variable | Default | What it controls |
| --- | --- | --- |
| `SAHAYA_API_URL` | `http://127.0.0.1:7861` | Where Vite forwards `/api` requests during development and preview. Set it to the backend origin without an `/api` suffix. |
| `VITE_WHATSAPP_URL` | Empty | The destination for the landing page's WhatsApp button. Leave it empty to open `/assistant`, or use a link such as `https://wa.me/94771234567` with your own number. |
| `VITE_INTRO_TIMEOUT_MS` | `8000` | How long the intro loader waits for the gate animation frames. On a slow connection the page skips straight to the site after this time. |

Restart Vite after editing `.env.local`. Vite embeds `VITE_*` values in the public build, so keep Google and channel credentials in the [API environment](../sahaya-api/README.md#configure-the-api-environment).

## Use the assistant

- **Chat** accepts questions in English, Sinhala, and Tamil. Choose a common question or type your own. The checklist panel beside the chat shows the documents to bring, fees, steps, official forms, the source, and the office. On a phone, open it with the **Checklist** button.
- **Voice call** uses your browser microphone. Grant access when prompted and use the end-call button when you finish.
- **Documents** explains a letter, checks document photos, or prepares a NIC form PDF. Use synthetic images for local testing.

Officers use [`/officer`](http://localhost:5173/officer) to review and approve service records. It stays switched off until `OFFICER_PASSWORD` is set in the API environment; see the [officer console guide](../sahaya-api/README.md#officer-console).

If these features cannot reach the backend, open [API health](http://127.0.0.1:7861/api/health) or use the health endpoint at your configured API address.

## Build and preview

```powershell
pnpm.cmd build
pnpm.cmd preview
```

The preview uses port 5173 by default. Stop the development server first if it is using that port.

To serve the website and API together, build the web app, then start or restart the web API. FastAPI serves `sahaya-web/dist` at [localhost:7861](http://127.0.0.1:7861/assistant). If you serve the build on a separate static host, configure that host to forward `/api` to the backend and serve `index.html` for `/assistant` and `/officer`.
