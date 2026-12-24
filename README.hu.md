# EseeCloud Camera – Home Assistant

🇬🇧 [English](https://github.com/maczkanicsg/eseecloud-camera/blob/main/README.md) · 🇭🇺 [Magyar](https://github.com/maczkanicsg/eseecloud-camera/blob/main/README.hu.md)

## Mihez való?

Ha a kameráidat a telefonodon az **EseeCloud** alkalmazásban nézed, és van hozzájuk egy **rögzítő doboz** (NVR), akkor ezzel a **Home Assistantban** is láthatod őket. Ilyen rendszert árul például a Hiseeu és a Jooan.

Kirakhatod a kamerák képét az irányítópultra, a világítás, a fűtés és a többi eszközöd mellé. A kép egyenesen a rögzítőből jön, a saját hálózatodon, felhő nélkül. Az EseeCloud alkalmazás közben ugyanúgy használható marad.

**Mire nem jó?** Hangot, visszajátszást és mozgásjelzést nem ad, ezekre maradjon az EseeCloud. Rögzítő nélküli, önálló kamerával nincs kipróbálva.

## Mit tud?

- Magától megtalálja a rögzítőt a hálózaton.
- Magától felveszi az összes kamerát, akár 3, akár 10 van. Az új kamera később is magától megjelenik.
- A kép azonnal megjelenik kicsiben, és rögtön utána élesre (HD) vált. Koppintásra élőkép.
- Saját kártya: a listából kipipálod, melyik kamera kerüljön rá.
- 12 nyelven tud: angol, magyar, német, francia, spanyol, olasz, portugál, holland, lengyel, cseh, szlovák, román. A Home Assistant nyelvét követi, a kártyán mást is választhatsz.

## Mi kell hozzá?

- Home Assistant **2026.11 vagy újabb**. Ebben már benne van a Marketplace, amiből ez települ, mást nem kell hozzá telepíteni.
- Egy ingyenes [GitHub](https://github.com/signup)-fiók. Telepítéskor a Home Assistant kérheti, hogy kapcsold össze vele.
- A rögzítő legyen bekapcsolva, és ugyanazon a hálózaton, mint a Home Assistant.
- A rögzítő **eszközjelszava**. Ez nem az EseeCloud-fiókod jelszava, hanem az, amelyik magához a rögzítőhöz tartozik. Nézd meg a rögzítő dobozát, a matricáját, vagy az alkalmazásban az eszköz beállításait. Ha sehol sem találod, a rögzítő gyári visszaállítása után tudsz újat megadni. Utána a kamerákat valószínűleg újra kell párosítani.

## Telepítés

**1. Másold be a linket**

- A Home Assistantban: **Beállítások → Marketplace**. Ha figyelmeztetést mutat, olvasd el és fogadd el.
- Jobb fent: **Hozzáadás hivatkozásból**. Telefonon ez csak egy láncszem ikon, + jellel.
- Másold be ezt, és nyomd meg a **Hozzáadás** gombot:

  ```
  https://github.com/maczkanicsg/eseecloud-camera
  ```
- Ha GitHub-kapcsolatot kér, kapsz egy kódot. Azt írd be a GitHub oldalán, és engedélyezd.

**2. Telepítsd**

- Keress rá a Marketplace-ben: **EseeCloud Camera**. Bökj rá, majd **Telepítés**.
- Nyomd meg a **Home Assistant újraindítása** gombot, és várj egy-két percet.

**3. Vedd fel a kamerákat**

- **Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása → EseeCloud Camera.**
- Pár másodperc alatt megkeresi a rögzítőt. Válaszd ki, írd be az eszközjelszót, és kész. A kamerákat magától felveszi.

<details>
<summary>Gyorsabban, gombokkal</summary>

Telepítés: [![Megnyitás a Home Assistantban](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=maczkanicsg&repository=eseecloud-camera&category=integration)

Beállítás az újraindítás után: [![Integráció hozzáadása](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=eseecloud_nvr)

Ha az oldal a Home Assistantod címét kéri, azt írd be, amivel be szoktál lépni.

</details>

<details>
<summary>Régebbi, 2026.10-es Home Assistanttal</summary>

Ebben még nincs Marketplace, a [HACS](https://hacs.xyz/docs/use/) kell hozzá. HACS → jobb fent a három pont → egyéni tárolók, ugyanezzel a címmel, integráció típussal.

</details>

## A kártya

Az irányítópulton: **Szerkesztés → Kártya hozzáadása**. Válassz ki egy kamerát, és alatta fel is ajánlja a „EseeCloud Camera” kártyát. A „Kártya szerint” fülön is megtalálod, ha rákeresel: *eseecloud*.

A kártya beállításánál kipipálod, melyik kamera legyen rajta. Többet is választhatsz, átnevezheted és sorba rakhatod őket. Ha telepítés után nem látod a kártyát, frissítsd az oldalt, telefonon zárd be és nyisd meg újra az alkalmazást.

## Ha valami nem megy

| Mit látsz? | Mit tegyél? |
|---|---|
| Nem találja a rögzítőt | Add meg kézzel a címét. A routered listájában vagy a rögzítő hálózati beállításainál találod. |
| Rossz a jelszó | A rögzítő eszközjelszava kell, nem az EseeCloud-fióké. |
| Egy kamera nem elérhető | A rögzítő nem látja a kamerát. Nézd meg, van-e áram alatt. |
| Homályos marad a kép | A rögzítő épp nem tud éles képet adni, például mert más is nézi. Kb. egy perc múlva magától újra próbálja. |

A képminőséget az integráció **Beállítás** gombjánál változtathatod meg.

## Amit jó tudni

- Csak a rögzítővel beszél, a saját hálózatodon belül. Beállítást nem módosít rajta.
- A rögzítő gyengén titkosítja a jelszavát, ezért olyat használj hozzá, amit máshol nem.
- Kipróbálva: K8510-W rögzítő (3.6.2.11 firmware), 3 kamerával.

## Köszönet

A videó protokollja: [dooxlait/hiseeu-kp2p](https://github.com/dooxlait/hiseeu-kp2p), a rögzítő HTTP-felülete: [meust3/home-assistant-jooan-nvr](https://github.com/meust3/home-assistant-jooan-nvr) (mindkettő MIT). Az EseeCloudhoz hivatalosan nincs köze.
