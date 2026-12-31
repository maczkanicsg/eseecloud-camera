# EseeCloud Camera – Home Assistant

🇬🇧 [English](https://github.com/maczkanicsg/eseecloud-camera/blob/main/README.md) · 🇭🇺 [Magyar](https://github.com/maczkanicsg/eseecloud-camera/blob/main/README.hu.md)

## What is it for?

If you watch your cameras in the **EseeCloud** phone app and they are connected to a **recorder box** (NVR), this shows them in **Home Assistant** too. Hiseeu and Jooan sell such kits, among others.

Put your cameras on the dashboard, next to your lights, heating and other devices. The pictures come straight from the recorder on your own network, without the cloud. The EseeCloud app keeps working as before.

**What is it not for?** There is no sound or playback, so keep the EseeCloud app for those. Stand-alone cameras without a recorder are untested.

## Features

- Finds the recorder on your network by itself.
- Adds all cameras by itself, whether there are 3 or 10. Cameras added later appear on their own.
- A small picture at once, replaced by the sharp (HD) one a moment later. Tap for live video.
- Recognises what moves: a person, a vehicle, an animal, or nothing worth mentioning. This runs on your own machine; no picture is sent anywhere for it.
- Alerts with a picture to the phones you choose, but only while nobody is at home.
- Keeps the pictures of the alerts for a week, or as long as you like, and learns when you tell it what was on them.
- Turns cameras that can be turned, and remembers positions.
- Its own dashboard cards: still pictures, live video, and the pictures of the alerts.
- 12 languages: English, Hungarian, German, French, Spanish, Italian, Portuguese, Dutch, Polish, Czech, Slovak and Romanian. It follows the language of Home Assistant, and you can choose another one on the card.

## What do I need?

- Home Assistant **2026.11 or newer**. It has the Marketplace built in, so nothing else has to be installed.
- A free [GitHub](https://github.com/signup) account. Home Assistant may ask you to connect it during installation.
- The recorder switched on, and on the same network as Home Assistant. The model K8510-W is tested; others of this kind should work too.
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

## The cards

On the dashboard: **Edit → Add card**. Pick a camera, and the "EseeCloud Camera" card is suggested for it. You also find it on the "By card" tab when you search for *eseecloud*.

In the settings of the card, tick the cameras you want on it. You can choose several, rename them, change their order, and pick the language. If the card is missing after the installation, reload the page; on a phone, close and reopen the app.

There are two more, when you search for *eseecloud*:

- **EseeCloud Camera, live:** live video at once, without a tap. It only plays while you can see it. Live video needs much more data than still pictures, so think twice on a mobile connection.
- **EseeCloud Camera, motions:** the pictures of the alerts, or of all motions, day by day.

## Alerts to your phone

**Settings → Devices & services → EseeCloud Camera → the gear → Alerts to phones.** There you choose:

- **Who gets the alerts.** The phones need the Home Assistant app.
- **Whose presence keeps it silent.** People, phones, cars, or a switch of your own. While any of them is at home, there is no alert. For a house that is not your home, choose its zone.
- **What it alerts about:** people, vehicles, animals.
- **Which cameras,** and which of them are indoors. Indoor cameras only alert about people, not about pets.
- **Quiet message when nobody is recognised.** If something moves but no person is recognised, a silent notification brings the picture, so that you can look for yourself.
- **How long the pictures are kept:** from not at all to a month. They stay on your own machine and are left out of backups.
- **Keep pictures of silent motions too** (off at first). Then every motion is kept, also while somebody is at home or it is muted, and the "motions" card can show all of them or only those that were alerted. This is how you teach it what it missed. An indoor camera will then keep pictures of the people who live there.

Is it somebody you know? Mute it for 1 or 3 hours, with the buttons of the notification or on the card. One mute counts for everybody, and anybody can end it. The card also shows why it is silent, for example "Silent, at home: Anna", so you notice if a phone is wrongly reported as at home.

For your own automations there are the actions `eseecloud_nvr.mute` and `eseecloud_nvr.unmute`, and a sensor with the states `active`, `muted` and `home`.

*This is a convenience, not an alarm system: a recognition can miss somebody, and a notification can arrive late.*

## Teaching it

Tap a picture on the "motions" card and answer **What was it?** Person, vehicle, animal or nothing. You do not have to, but it helps:

- If it often misses people on a camera, it becomes keener there; if it is often wrong, stricter.
- If you say "nothing", for example about a coat that looks like a person, it leaves out that spot next time. Somebody who is clearly visible is still reported, even there.

It learns separately for each camera, only in your home, and nothing is sent anywhere. Press the same answer again to take it back.

## Turning a camera

Tap a camera on the card, then tap the live video: the arrows appear. Another tap hides them. A short tap on an arrow turns it a little; hold the arrow to keep turning. **+ Save** remembers where it looks now. Hold a saved position to delete it.

Are the arrows in the way? Drag them by their middle to another corner. Each phone or computer remembers its own.

## If something does not work

| What do you see? | What to do |
|---|---|
| The recorder is not found | Enter its address yourself. It is listed in your router and in the recorder's network settings. |
| Wrong password | The device password of the recorder is needed, not that of the EseeCloud account. |
| A camera is unavailable | The recorder does not see the camera. Check its power. |
| No alert arrives | Look at the card: it says if it is muted or who is at home. Check that notifications are allowed for the Home Assistant app. |
| The picture stays blurry | The recorder cannot deliver a sharp picture right now, for example because somebody else is watching. It tries again by itself after about a minute. |

The live video starts in normal quality. The **HD** button above it makes it sharp for as long as you watch; that needs several times the data, and more work from your machine.

You can change the usual picture quality with the same gear, under "Pictures and motion". The recognition can be switched off there too.

## Good to know

- It only talks to the recorder, inside your own network. It never changes its settings, only the saved positions of cameras that turn.
- Alerts travel like every notification of the Home Assistant app, through the servers of Apple or Google. The picture is fetched by your phone from your own Home Assistant.
- Recorders of this kind protect their password poorly, so use one that you do not use elsewhere.

## Credits

The video protocol comes from [dooxlait/hiseeu-kp2p](https://github.com/dooxlait/hiseeu-kp2p), the recorder's HTTP API from [meust3/home-assistant-jooan-nvr](https://github.com/meust3/home-assistant-jooan-nvr) (both MIT). The recognition uses [YOLOX-Tiny](https://github.com/Megvii-BaseDetection/YOLOX) by Megvii (Apache 2.0), trained on public pictures. Not affiliated with EseeCloud.
