# PiKaraoke

<img width="588" alt="pikaraoke-banner" src="https://raw.githubusercontent.com/youngNW/pikaraoke-happy/master/docs/images/banner.png" />

This project is a modified fork of [vicwomg/pikaraoke](https://github.com/vicwomg/pikaraoke).<br>
PiKaraoke is a cross-platform karaoke server that brings the professional "KTV" experience to your home. It transforms your computer or Raspberry Pi into a dedicated karaoke station with a full-screen player and an instant web interface. Guests can join by simply scanning a QR code—no app downloads required—to browse your local library, manage the queue, and access countless karaoke hits from YouTube.

- 📱 Instant Mobile Remote: Search and queue songs from any smartphone—just scan and sing.
- 📺 Dedicated Player: High-performance splash screen that can be opened on any web browser for a true karaoke room feel.
- 🌐 YouTube & Local Media: Play your own files or access more from the web.
- 🎹 Live Pitch Shifting: Adjust the key of any song to match your vocal range.
- 🛠️ Admin Control: Manage the queue and settings via a password-protected admin mode.
- 📊 Session Management: Every night is recorded automatically—browse the play history, then see which songs and performers topped the charts.
- 🐧 Lightweight & Versatile: Runs anywhere from a basic Raspberry Pi to a high-end PC.<br>
=====New features added to pikaraoke-happy=====
- 📝 Subtitle Support: Download and display YouTube CC subtitles as a current line, nearby lines, or a full transcript.
- ⭐ Audience Scoring: Let the audience rate each performance.
- 👏 Audience Reactions: Trigger applause and cheer sound effects for the singer.

## Table of Contents

- [Supported Devices / OS / Platforms](#supported-devices--os--platforms)
- [Quick Install](#quick-install)
- [Manual Installation](#manual-installation-advanced-users)
- [Usage](#usage)
- [Docker](#docker-instructions)
- [Screenshots](#screenshots)
- [Contributing](#contributing)
- [Troubleshooting](#troubleshooting-and-guides)

## Supported Devices / OS / Platforms

- OSX
- Windows
- Linux
- Raspberry Pi 4 or higher (Pi3 works ok with overclocking)

## Manual install

### Prerequisites

- A modern web browser (Chrome/Chromium/Edge recommended)
- Python 3.10 or greater: [Python downloads](https://www.python.org/downloads/)
- FFmpeg (preferably a build with lib-rubberband for transposing): [FFmpeg downloads](https://ffmpeg.org/download.html)
- A js runtime installed to your PATH. [Node.js](https://nodejs.org/en/download/) is most common, [Deno](https://deno.com/) is probably easiest for non-developers.

### Install the pikaraoke package

The upstream project publishes a package named `pikaraoke` on PyPI. To install this fork, install directly from its GitHub repository with [uv](https://github.com/astral-sh/uv):

```sh
uv tool install --from git+https://github.com/youngNW/pikaraoke-happy.git pikaraoke-happy
```

With pip, use the fork's repository URL inside your virtual environment:

```sh
python -m pip install "git+https://github.com/youngNW/pikaraoke-happy.git"
```

## Usage

Run pikaraoke from the command line with:

```sh
pikaraoke
```

Launches the player in "headed" mode via your default browser. Scan the QR code to connect mobile remotes. Use `pikaraoke --headless` to run as a background server for external browsers.

See the help command `pikaraoke --help` for available options.

To update a uv installation of PiKaraoke Happy, run:

```sh
uv tool install --force --from git+https://github.com/youngNW/pikaraoke-happy.git pikaraoke-happy
```

## Docker instructions

PiKaraoke Happy's Docker image is published to GitHub Container Registry (GHCR) as `ghcr.io/youngnw/pikaraoke-happy`. Pushing a version tag such as `1.24.0` or `v1.24.0` builds and publishes a multi-platform image (`linux/amd64` and `linux/arm64`) and updates the `latest` tag. Docker Desktop (Windows/macOS) or Docker Engine (Linux) must be installed and running. The first package publish may be private by default; in the repository's GitHub **Packages** settings, change the container package visibility to **Public** before using it without authentication.

### Run the published image

The GHCR image is public and does not require `docker login`. Replace `<YOUR_LAN_IP>` with the LAN IP of the computer running Docker.

```sh
mkdir -p songs data
docker run -d --name pikaraoke-happy \
  -p 5555:5555 \
  -e TZ=Asia/Taipei \
  -v "$(pwd)/songs:/app/pikaraoke-songs" \
  -v "$(pwd)/data:/home/pikaraoke/.pikaraoke" \
  ghcr.io/youngnw/pikaraoke-happy:latest \
  -u http://<YOUR_LAN_IP>:5555
```

On Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force songs, data | Out-Null
docker run -d --name pikaraoke-happy `
  -p 5555:5555 `
  -e TZ=Asia/Taipei `
  -v "${PWD}/songs:/app/pikaraoke-songs" `
  -v "${PWD}/data:/home/pikaraoke/.pikaraoke" `
  ghcr.io/youngnw/pikaraoke-happy:latest `
  -u http://<YOUR_LAN_IP>:5555
```

### Build from source

To build the current checkout yourself, run the commands below from the repository root. This uses local source and does not need to pull the PiKaraoke Happy image from GHCR.

### Build and run on Linux

Use these commands when you want to build the current checkout yourself:

```sh
docker build -f build_scripts/docker/Dockerfile -t pikaraoke-happy:local .
mkdir -p songs data
docker run -d --name pikaraoke-happy \
  -p 5555:5555 \
  -e TZ=Asia/Taipei \
  -v "$(pwd)/songs:/app/pikaraoke-songs" \
  -v "$(pwd)/data:/home/pikaraoke/.pikaraoke" \
  pikaraoke-happy:local \
  -u http://<YOUR_LAN_IP>:5555
```

### Build and run on Windows (PowerShell)

Use these commands when you want to build the current checkout yourself. Run them from the repository root. Replace `<YOUR_LAN_IP>` with the Windows computer's LAN IP address. Docker Desktop must be using Linux containers.

```powershell
docker build -f build_scripts/docker/Dockerfile -t pikaraoke-happy:local .
New-Item -ItemType Directory -Force songs, data | Out-Null
docker run -d --name pikaraoke-happy `
  -p 5555:5555 `
  -e TZ=Asia/Taipei `
  -v "${PWD}/songs:/app/pikaraoke-songs" `
  -v "${PWD}/data:/home/pikaraoke/.pikaraoke" `
  pikaraoke-happy:local `
  -u http://<YOUR_LAN_IP>:5555
```

Open `http://<YOUR_LAN_IP>:5555` from the Docker host or another device on the same network. Replace the timezone with a [TZ database identifier](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones) if needed. The `songs` and `data` folders keep your media and settings when the container is recreated.

To view logs, run `docker logs -f pikaraoke-happy`. To stop and remove the container, run `docker rm -f pikaraoke-happy`; the local `songs` and `data` folders remain.

The same local build is available through the included Compose example: copy `build_scripts/docker/docker-compose.yml.example` to `docker-compose.yml`, set `TZ` and `-u http://<YOUR_LAN_IP>:5555` in its `environment` and `command`, then run `docker compose up -d --build` from the repository root. Compose builds the image locally.


To run under a path prefix (e.g., `/karaoke`), add `--base-path /your-path` and set `-u` to the public origin. Example: `--base-path /karaoke -u https://example.com`. PiKaraoke will generate links under `/karaoke` automatically. For reverse proxy setups, the proxy must forward both HTTP and WebSocket traffic for that path to PiKaraoke. Path-based nginx-proxy setups typically also need `VIRTUAL_PATH=/karaoke` with `VIRTUAL_DEST=/`.

## Screenshots

<div style="display: flex; flex-wrap: wrap;">
<img width="250" alt="pikaraoke-nowplaying" src="https://raw.githubusercontent.com/vicwomg/pikaraoke/master/docs/images/screenshot-now-playing.png">
<img width="250" alt="pikaraoke-queue" src="https://raw.githubusercontent.com/vicwomg/pikaraoke/master/docs/images/screenshot-queue.png">
<img width="250" alt="pikaraoke-browse" src="https://raw.githubusercontent.com/vicwomg/pikaraoke/master/docs/images/screenshot-songs-all.png">
<img width="250" alt="pikaraoke-search" src="https://raw.githubusercontent.com/vicwomg/pikaraoke/master/docs/images/screenshot-songs-search.png">
<img width="250" alt="pikaraoke-add-new" src="https://raw.githubusercontent.com/vicwomg/pikaraoke/master/docs/images/screenshot-add-new.png">
<img width="250" alt="pikaraoke-play-history" src="https://raw.githubusercontent.com/vicwomg/pikaraoke/master/docs/images/screenshot-play-history.png">
<img width="400" alt="pikaraoke-tv2" src="https://raw.githubusercontent.com/vicwomg/pikaraoke/master/docs/images/tv.png">
</div>

## Contributing

Contributions are welcome. See the [development guide](https://github.com/youngNW/pikaraoke-happy/blob/master/docs/development.md) for setup, tests and the PR conventions.

## Troubleshooting and guides

See the [Troubleshooting wiki](https://github.com/youngNW/pikaraoke-happy/wiki/Troubleshooting) for help with issues.

There are also some great guides [on the upstream wiki](https://github.com/vicwomg/pikaraoke/wiki/) to running PiKaraoke in all manner of places including Android, Chromecast, and embedded TVs.
