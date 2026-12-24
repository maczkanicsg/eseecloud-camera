# EseeCloud Camera – Home Assistant

🇬🇧 [English](https://github.com/maczkanicsg/eseecloud-camera/blob/main/README.md) · 🇭🇺 [Magyar](https://github.com/maczkanicsg/eseecloud-camera/blob/main/README.hu.md)

## What is it for?

If you watch your cameras in the **EseeCloud** phone app and they are connected to a **recorder box** (NVR), this shows them in **Home Assistant** too. Hiseeu and Jooan sell such kits, among others.

Put your cameras on the dashboard, next to your lights, heating and other devices. The pictures come straight from the recorder on your own network, without the cloud. The EseeCloud app keeps working as before.

**What is it not for?** There is no sound, playback or motion detection, so keep the EseeCloud app for those. Stand-alone cameras without a recorder are untested.

## Features

- Finds the recorder on your network by itself.
- Adds all cameras by itself, whether there are 3 or 10. Cameras added later appear on their own.
- A small picture at once, replaced by the sharp (HD) one a moment later. Tap for live video.
- Its own dashboard card: tick the cameras you want on it.
- 12 languages: English, Hungarian, German, French, Spanish, Italian, Portuguese, Dutch, Polish, Czech, Slovak and Romanian. It follows the language of Home Assistant, and you can choose another one on the card.

## What do I need?

- Home Assistant **2026.11 or newer**. It has the Marketplace built in, so nothing else has to be installed.
- A free [GitHub](https://github.com/signup) account. Home Assistant may ask you to connect it during installation.
- The recorder switched on, and on the same network as Home Assistant.
- The **device password of the recorder**. This is not the password of your EseeCloud account. Look at the box or the sticker of the recorder, or at the device settings in the app. If you cannot find it, reset the recorder to factory settings and set a new one; the cameras probably have to be paired again.

## Installation

**1. Paste the link**

- In Home Assistant: **Settings → Marketplace**. If you see a warning, read and accept it.
- At the top right: **Add from link**. On a phone this is just a chain icon with a + sign.
- Paste this and press **Add**:

  ```
  https://github.com/maczkanicsg/eseecloud-camera
  ```
- If it asks for a GitHub connection, you get a code. Enter it on GitHub and approve.

**2. Install**

- Search the Marketplace for **EseeCloud Camera**, open it and press **Install**.
- Press **Restart Home Assistant** and wait a minute or two.

**3. Add your cameras**

- **Settings → Devices & services → Add integration → EseeCloud Camera.**
- It finds the recorder in a few seconds. Choose it, enter the device password, and that is it. The cameras are added by themselves.

<details>
<summary>Faster, with buttons</summary>

Install: [![Open in Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=maczkanicsg&repository=eseecloud-camera&category=integration)

Set up after the restart: [![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=eseecloud_nvr)

If the page asks for the address of your Home Assistant, enter the one you use to log in.

</details>

<details>
<summary>With the older Home Assistant 2026.10</summary>

It has no Marketplace yet and needs [HACS](https://hacs.xyz/docs/use/). HACS → three dots at the top right → custom repositories, with the same address, type integration.

</details>

## The card

On the dashboard: **Edit → Add card**. Pick a camera, and the "EseeCloud Camera" card is suggested for it. You also find it on the "By card" tab when you search for *eseecloud*.

In the settings of the card, tick the cameras you want on it. You can choose several, rename them, change their order, and pick the language. If the card is missing after the installation, reload the page; on a phone, close and reopen the app.

## If something does not work

| What do you see? | What to do |
|---|---|
| The recorder is not found | Enter its address yourself. It is listed in your router and in the recorder's network settings. |
| Wrong password | The device password of the recorder is needed, not that of the EseeCloud account. |
| A camera is unavailable | The recorder does not see the camera. Check its power. |
| The picture stays blurry | The recorder cannot deliver a sharp picture right now, for example because somebody else is watching. It tries again by itself after about a minute. |

You can change the picture quality in the options of the integration.

## Good to know

- It only talks to the recorder, inside your own network, and never changes its settings.
- The recorder protects its password poorly, so use one that you do not use elsewhere.
- Tested with a K8510-W recorder (firmware 3.6.2.11) and three cameras.

## Credits

The video protocol comes from [dooxlait/hiseeu-kp2p](https://github.com/dooxlait/hiseeu-kp2p), the recorder's HTTP API from [meust3/home-assistant-jooan-nvr](https://github.com/meust3/home-assistant-jooan-nvr) (both MIT). Not affiliated with EseeCloud.
