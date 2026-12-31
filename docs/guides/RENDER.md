# Deploy ArenaNet on Render

[Play the hosted game](https://arenanet.onrender.com/) · [Health check](https://arenanet.onrender.com/healthz)

## Create a service

1. [Deploy ArenaNet to Render](https://render.com/deploy?repo=https://github.com/LakshayRathore18/ArenaNet) and sign in. Alternatively open [Render Dashboard](https://dashboard.render.com/), select **New → Blueprint** and connect `LakshayRathore18/ArenaNet`.
2. If prompted, name the Blueprint `arenanet`, select `main` and keep the path `render.yaml`. Check that the preview creates **one new Free web service in Singapore**. The Blueprint installs Python dependencies and uses Node 22 to build React before launching one Uvicorn worker. [Blueprint](../../render.yaml) · [Render runtimes](https://render.com/docs/native-runtimes)
3. Select **Deploy Blueprint**. Open the service when it is live. Use the HTTPS address Render assigns. Append `/healthz` to check for `{"status":"ok"}`. The app takes the allowed browser origin from [RENDER_EXTERNAL_URL](https://render.com/docs/environment-variables). Leave `ARENA_ALLOWED_ORIGINS` unset for this URL.
4. Open the same HTTPS address on both devices. Create a room, share its code privately, join, steer and compare final scores and tick. Try a rematch. This checks the secure WebSocket path as well as page loading. If the lobby loads but creation fails, check the address and Origin settings.

## Updating an existing service

Anyone can reach the service and create a room. Use it for a small playtest with trusted guests. Hosted metrics are disabled. [Free services](https://render.com/docs/free) can take time to wake after inactivity. Restarts and redeploys erase rooms.

Automatic code deploys are off to avoid interrupting matches. For later code changes use **Manual Deploy → Deploy latest commit** between games. Blueprint sync applies configuration from `render.yaml`. Reload both clients after a protocol change. [Render Blueprint guide](https://render.com/docs/infrastructure-as-code)

After the directory change, keep the service root at the repository root and sync the [Blueprint](../../render.yaml) before deploying. The build installs `backend/requirements.txt` and builds `frontend/`. The start command uses `--app-dir backend`. For a service created without a Blueprint, copy both commands and the runtime versions from the same file.
