# SoundTouch Remote

A tiny, zero-dependency web remote for a Bose **SoundTouch** speaker (tested on a
Wave SoundTouch 20, firmware 27.0.6) — for when the official SoundTouch phone app
can't find your speaker, or you've given up on it entirely.

It talks directly to the speaker's local HTTP WebAPI on port `8090` and needs nothing
but Python 3 (stdlib only).

![remote](https://img.shields.io/badge/deps-none-brightgreen) ![python](https://img.shields.io/badge/python-3.x-blue)

## Why this exists

After a Bose app update, the SoundTouch app stopped discovering an ethernet-wired
speaker, even though the speaker was fully online and reachable on the LAN. The
diagnosis turned out to be two things:

1. **Stale mDNS responder** — the speaker had stopped advertising its
   `_soundtouch._tcp` Bonjour service, which is the *only* thing the app browses for.
   A reboot restored it (see [Reboot](#rebooting-the-speaker)).
2. **Cross-VLAN multicast** — phone and speaker on different subnets, so mDNS
   couldn't cross even when it was advertising. (Fix: an mDNS reflector between the
   VLANs, or just put the phone on the speaker's subnet to add it.)

Along the way it became clear the app is largely unnecessary: **Spotify Connect** and
**AirPlay** run independently of Bose's cloud and still work fine. This remote covers
the rest (power, volume, transport), so the app can be uninstalled.

> **Heads-up — TuneIn is dead.** Bose decommissioned the SoundTouch streaming cloud,
> so on-device internet-radio presets now return `INVALID_SOURCE` and can't play.
> For web radio, play it in any app on your phone/Mac and **AirPlay it to the
> speaker**. That's why this remote has no preset/radio browser — there's nothing
> left on the speaker side to browse.

## Usage

```sh
# defaults to speaker at 192.168.66.146
python3 soundtouch-remote.py

# or point it at your speaker / change the local port
SPEAKER=192.168.1.50 PORT=8095 python3 soundtouch-remote.py
```

Then open **http://localhost:8095/**.

You get: now-playing (with album art), play/pause, prev/next, a volume slider, mute,
power, and AUX. The UI polls the speaker every 3 seconds.

### Finding your speaker's IP

Check your router's DHCP leases, or browse for it via mDNS:

```sh
dns-sd -B _soundtouch._tcp local.      # macOS
avahi-browse -rt _soundtouch._tcp      # Linux
```

If nothing shows up but the speaker is powered and online, its mDNS responder is
probably stale — reboot it.

## Rebooting the speaker

The speaker exposes a diagnostic console on TCP port `17000`. To reboot it without
walking over to pull the plug:

```sh
printf 'sys reboot\r\n' | nc 192.168.66.146 17000     # -> "Rebooting system"
```

It returns in ~3–4 minutes (port 80 first, then the `:8090` API; sometimes under a
minute). This is the fix for two different symptoms:

- **"The app can't find my speaker"** — it restarts the mDNS responder so
  `_soundtouch._tcp` gets advertised again.
- **"Spotify Connect connects but no sound"** — see
  [below](#spotify-connect-connects-but-no-sound).

> **Do not** send `sys reset` — that's a factory wipe (unregisters the speaker, clears
> config). `sys reboot` is safe and preserves everything.

## Spotify Connect connects but no sound

Symptom: the speaker shows up in the Spotify app's Connect picker, the app says it's
playing on it, but the speaker stays silent (and stays in `STANDBY`). Radio/AirPlay
still work. Seen Nov 2026, well after the Bose cloud shutdown.

Cause: the on-device Spotify eSDK (the Connect receiver, port `8200`) got stuck holding
a session that no longer exists. You can see it without touching the phone:

```sh
curl -s http://192.168.66.146:8200/zc?action=getInfo
```

Healthy idle looks like `"activeUser":""`. The wedged state shows a user name in
`activeUser` while `:8090/now_playing` reports `source="STANDBY"` — the receiver
thinks someone is already connected, so the real session never starts audio.

Fix: `sys reboot` on port `17000` (see [Rebooting the speaker](#rebooting-the-speaker)).
After the reboot `activeUser` is empty again and `_spotify-connect._tcp` is
re-advertised; pick the speaker in the Spotify app and it plays. No re-linking,
factory reset or Bose app involved — none of that is needed (or possible) anymore.

> The `SPOTIFY` source with your Bose-linked account that still shows `READY` in
> `:8090/sources` is the old cloud path and is dead. Only use the Connect picker inside
> the Spotify app.

## How it works

Browsers can't call the speaker's API directly (it sends no CORS headers), so the
script runs a small same-origin proxy:

| Route                | Method | Action |
|----------------------|--------|--------|
| `/`                  | GET    | Serves the remote UI |
| `/st/<path>`         | GET    | Proxies to `http://SPEAKER:8090/<path>` (e.g. `/st/now_playing`) |
| `/press/<KEY>`       | POST   | Sends a `<key>` press+release (e.g. `PLAY_PAUSE`, `NEXT_TRACK`, `POWER`) |
| `/volume/<n>`        | POST   | Sets absolute volume `0–100` |

### Useful SoundTouch WebAPI endpoints (port 8090)

Read-only (GET): `/info`, `/now_playing`, `/volume`, `/sources`, `/presets`,
`/getZone`, `/networkInfo`, `/getActiveWirelessProfile`.

Control (POST): `/key` (`<key state="press" sender="Gabbo">PLAY_PAUSE</key>` then
`release`), `/volume` (`<volume>30</volume>`), `/select` (a `<ContentItem>`).

Common keys: `PLAY`, `PAUSE`, `PLAY_PAUSE`, `STOP`, `PREV_TRACK`, `NEXT_TRACK`,
`VOLUME_UP`, `VOLUME_DOWN`, `MUTE`, `POWER`, `AUX_INPUT`, `PRESET_1`…`PRESET_6`.

### Other open ports

`80` web setup · `8090` WebAPI · `8200` Spotify Connect ZeroConf (`/zc?action=getInfo`) ·
`8080`/`8091` internal · `17000` diagnostic console · `17008` offline firmware upload
(`/update.html`).

## Notes / caveats

- Volume keys (`VOLUME_UP`/`DOWN`) are no-ops while the speaker is in standby; the
  remote's slider uses absolute `/volume` which works in any state.
- This is for **your own speaker on your own network**. No auth — anyone on the LAN
  can hit the API.
- Don't touch the `:17008` firmware-upload page unless you have the exact correct
  file; it's the one real way to brick a healthy unit.
