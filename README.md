# Eseecloud kamerák – Home Assistant

🇬🇧 [English below](#english)

## Mihez való?

Ha a kameráidat a telefonodon az **Eseecloud** alkalmazásban nézed, és van hozzájuk egy **rögzítő doboz** (NVR), akkor ezzel a **Home Assistantban** is láthatod őket. Ilyen rendszert árul például a Hiseeu és a Jooan.

Kirakhatod a kamerák képét az irányítópultra, a világítás, a fűtés és a többi eszközöd mellé. A kép egyenesen a rögzítőből jön, a saját hálózatodon, felhő nélkül. Az Eseecloud alkalmazás közben ugyanúgy használható marad.

**Mire nem jó?** Hangot, visszajátszást és mozgásjelzést nem ad, ezekre maradjon az Eseecloud. Rögzítő nélküli, önálló kamerával nincs kipróbálva.

## Mit tud?

- Magától megtalálja a rögzítőt a hálózaton.
- Magától felveszi az összes kamerát, akár 3, akár 10 van. Az új kamera később is magától megjelenik.
- A kép azonnal megjelenik kicsiben, és rögtön utána élesre (HD) vált. Koppintásra élőkép.
- Saját kártya: a listából kipipálod, melyik kamera kerüljön rá.

## Mi kell hozzá?

- Home Assistant **2026.11 vagy újabb**. Ebben már benne van a Marketplace, amiből ez települ, mást nem kell hozzá telepíteni.
- Egy ingyenes [GitHub](https://github.com/signup)-fiók. Telepítéskor a Home Assistant kérheti, hogy kapcsold össze vele.
- A rögzítő legyen bekapcsolva, és ugyanazon a hálózaton, mint a Home Assistant.
- A rögzítő **eszközjelszava**. Ez nem az Eseecloud-fiókod jelszava, hanem az, amelyik magához a rögzítőhöz tartozik. Nézd meg a rögzítő dobozát, a matricáját, vagy az alkalmazásban az eszköz beállításait.

## Telepítés

**1. Másold be a linket**

- A Home Assistantban: **Beállítások → Marketplace**. Ha figyelmeztetést mutat, olvasd el és fogadd el.
- Jobb fent: **Hozzáadás hivatkozásból**. Telefonon ez csak egy láncszem ikon, + jellel.
- Másold be ezt, és nyomd meg a **Hozzáadás** gombot:

  ```
  https://github.com/maczkanicsg/eseecloud-kamerak
  ```
- Ha GitHub-kapcsolatot kér, kapsz egy kódot. Azt írd be a GitHub oldalán, és engedélyezd.

**2. Telepítsd**

- Keress rá a Marketplace-ben: **Eseecloud kamerák**. Bökj rá, majd **Telepítés**.
- Nyomd meg a **Home Assistant újraindítása** gombot, és várj egy-két percet.

**3. Vedd fel a kamerákat**

- **Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása → Eseecloud kamerák.**
- Pár másodperc alatt megkeresi a rögzítőt. Válaszd ki, írd be az eszközjelszót, és kész. A kamerákat magától felveszi.

<details>
<summary>Gyorsabban, gombokkal</summary>

Telepítés: [![Megnyitás a Home Assistantban](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=maczkanicsg&repository=eseecloud-kamerak&category=integration)

Beállítás az újraindítás után: [![Integráció hozzáadása](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=eseecloud_nvr)

Ha az oldal a Home Assistantod címét kéri, azt írd be, amivel be szoktál lépni.

</details>

<details>
<summary>Régebbi, 2026.10-es Home Assistanttal</summary>

Ebben még nincs Marketplace, a [HACS](https://hacs.xyz/docs/use/) kell hozzá. HACS → jobb fent a három pont → egyéni tárolók, ugyanezzel a címmel, integráció típussal.

</details>

## A kártya

Az irányítópulton: **Szerkesztés → Kártya hozzáadása**. Válassz ki egy kamerát, és alatta fel is ajánlja a „Kamerák (Eseecloud)” kártyát. A „Kártya szerint” fülön is megtalálod, ha rákeresel: *eseecloud*.

A kártya beállításánál kipipálod, melyik kamera legyen rajta. Többet is választhatsz, átnevezheted és sorba rakhatod őket. Ha telepítés után nem látod a kártyát, frissítsd az oldalt, telefonon zárd be és nyisd meg újra az alkalmazást.

## Ha valami nem megy

| Mit látsz? | Mit tegyél? |
|---|---|
| Nem találja a rögzítőt | Add meg kézzel a címét. A routered listájában vagy a rögzítő hálózati beállításainál találod. |
| Rossz a jelszó | A rögzítő eszközjelszava kell, nem az Eseecloud-fióké. |
| Egy kamera nem elérhető | A rögzítő nem látja a kamerát. Nézd meg, van-e áram alatt. |
| Homályos marad a kép | A rögzítő épp nem tud éles képet adni, például mert más is nézi. Kb. egy perc múlva magától újra próbálja. |

A képminőséget az integráció **Beállítás** gombjánál változtathatod meg.

## Amit jó tudni

- Csak a rögzítővel beszél, a saját hálózatodon belül. Beállítást nem módosít rajta.
- A rögzítő gyengén titkosítja a jelszavát, ezért olyat használj hozzá, amit máshol nem.
- Kipróbálva: K8510-W rögzítő (3.6.2.11 firmware), 3 kamerával.

---

## English

**What is it for?** If you watch your cameras in the **Eseecloud** phone app and they are connected to a **recorder box** (NVR), this shows them in **Home Assistant** too. Hiseeu and Jooan sell such kits, among others. The pictures come straight from the recorder on your own network, without the cloud, and the app keeps working as before.

**What is it not for?** There is no sound, playback or motion detection. Stand-alone cameras without a recorder are untested.

- Finds the recorder on your network and adds every paired camera by itself; cameras added later appear on their own.
- A small picture at once, replaced by the HD one a moment later. Live video on tap (converted to H.264, so it plays on every phone).
- Comes with its own dashboard card with a camera picker.

**Install (Home Assistant 2026.11 or newer):** *Settings → Marketplace → Add from link* → `https://github.com/maczkanicsg/eseecloud-kamerak` → install → restart → *Settings → Devices & services → Add integration → Eseecloud kamerák*. On 2026.10 use HACS and add the same address as a custom repository. You need the **device password of the recorder**, not that of your Eseecloud account.

**Card:** *Edit dashboard → Add card*, pick one of the cameras and choose "Cameras (Eseecloud)".

Only the recorder on your own network is contacted, and its settings are never changed. The recorder protects its password poorly, so use one that you do not use elsewhere. Tested with a K8510-W recorder (firmware 3.6.2.11) and three cameras.

## Köszönet / Credits

The video protocol comes from [dooxlait/hiseeu-kp2p](https://github.com/dooxlait/hiseeu-kp2p), the recorder's HTTP API from [meust3/home-assistant-jooan-nvr](https://github.com/meust3/home-assistant-jooan-nvr) (both MIT). Not affiliated with Eseecloud.
