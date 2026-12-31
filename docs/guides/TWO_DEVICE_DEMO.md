# Play Air Hockey on two devices

For the simplest setup, open the [hosted game](https://arenanet.onrender.com/) on both devices and skip to [Play and verify](#play-and-verify). The Windows instructions below are for hosting your own game locally.

Use two people, two devices such as a laptop and a phone, and a trusted private network. Both browsers use the server's exact page address. The Windows setup below binds one LAN address and can limit the temporary firewall rule to the second device's IP. The [local startup recipe](../../README.md#run-locally) still defaults to loopback.

## Start on Windows

1. Connect both devices to the private network. Find their IPv4 addresses. On Windows use `ipconfig` or `Get-NetIPConfiguration` and read the active adapter. Check that the Windows network profile is Private with `Get-NetConnectionProfile`. On a network that isolates peers, use a trusted network that allows them to connect.
2. Activate the project environment and build the React client using the [README](../../README.md#run-locally). In that shell, enter the host's LAN IPv4 address and start ArenaNet.

   ```powershell
   $arenaLanIp = Read-Host 'Host LAN IPv4 address'
   $arenaOrigin = "http://${arenaLanIp}:8000"
   $env:ARENA_ALLOWED_ORIGINS = $arenaOrigin
   python -m uvicorn app.main:app --app-dir backend --host $arenaLanIp --port 8000 --workers 1 --ws websockets --ws-max-size 512 --ws-max-queue 16 --ws-ping-interval 5 --ws-ping-timeout 5
   ```

3. On both devices open the same address shown by Uvicorn, including port 8000. To isolate a network problem, try `/healthz` first and look for `{"status":"ok"}`. Return to `/` and create or join a room to verify the WebSocket.
4. If the host page works and the guest cannot connect, check the network profile and peer reachability. If Windows Firewall is blocking the guest, open PowerShell as administrator on the host and add a rule scoped to these two addresses and TCP port 8000. Keep that shell open for teardown. [Microsoft firewall documentation](https://learn.microsoft.com/en-us/powershell/module/netsecurity/new-netfirewallrule)

   ```powershell
   $arenaLanIp = Read-Host 'Host LAN IPv4 address'
   $arenaGuestIp = Read-Host 'Second device LAN IPv4 address'
   $arenaFirewallRule = "ArenaNet-Demo-$([guid]::NewGuid())"
   New-NetFirewallRule -Name $arenaFirewallRule -DisplayName 'ArenaNet private demo' -Direction Inbound -Action Allow -Protocol TCP -LocalAddress $arenaLanIp -LocalPort 8000 -RemoteAddress $arenaGuestIp -Profile Private
   ```

Windows native Python is the simplest option if WSL uses its default NAT network. WSL's mirrored mode has different firewall and reachability requirements. If the second device cannot load a WSL-hosted page, use the Windows recipe or follow the [Microsoft WSL networking guide](https://learn.microsoft.com/en-us/windows/wsl/networking#accessing-a-wsl-2-distribution-from-your-local-area-network-lan).

## Play and verify

1. Player A selects **Create room**. Share the invite code with player B. If the browser cannot copy from plain HTTP on the LAN, the button selects the code for manual copying.
2. Player B opens the same address, enters the code and selects **Join room**. Both pages should show the countdown and their own seat.
3. Both players defend the bottom goal. Drag on your half with a finger or mouse, or use arrows / WASD. Check each paddle reacts immediately and moves on the other screen in the rotated direction. Watch for pauses or jumps during long drags. Compare the final tick, score and winner when one player reaches five. Both players select **Rematch** within 30 seconds and verify a fresh 0–0 round with the same seats.
4. Refresh one tab during countdown or play. The same seat should return to the same room. Then try leaving during a round. The player who stays should see the board pause and receive a forfeit when the grace period expires. They can then start a fresh room.
5. For a documented playtest, add a short receipt to the [handoff](../project/HANDOFF.md) with the date, commit, device and browser versions, both steering actions, observed lag, final tick, score, result and rematch outcome. Use seat labels and omit IP addresses and invite codes.

If the page loads but creating or joining fails, check that the address bar, including host and port, matches `ARENA_ALLOWED_ORIGINS` exactly. A page served over HTTPS uses a secure WebSocket at the same address. Keep plain HTTP and WebSocket traffic inside a trusted test LAN.

## Stop the demo

Press Ctrl+C in the server shell and run `Remove-Item Env:ARENA_ALLOWED_ORIGINS` there. If you added a temporary firewall rule, run `Remove-NetFirewallRule -Name $arenaFirewallRule` in the same administrator shell. Use the loopback startup command for the next local session.
