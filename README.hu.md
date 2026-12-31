# EseeCloud Camera – Home Assistant

🇬🇧 [English](https://github.com/maczkanicsg/eseecloud-camera/blob/main/README.md) · 🇭🇺 [Magyar](https://github.com/maczkanicsg/eseecloud-camera/blob/main/README.hu.md)

## Mihez való?

Ha a kameráidat a telefonodon az **EseeCloud** alkalmazásban nézed, és van hozzájuk egy **rögzítő doboz** (NVR), akkor ezzel a **Home Assistantban** is láthatod őket. Ilyen rendszert árul például a Hiseeu és a Jooan.

Kirakhatod a kamerák képét az irányítópultra, a világítás, a fűtés és a többi eszközöd mellé. A kép egyenesen a rögzítőből jön, a saját hálózatodon, felhő nélkül. Az EseeCloud alkalmazás közben ugyanúgy használható marad.

**Mire nem jó?** Hangot és visszajátszást nem ad, ezekre maradjon az EseeCloud. Rögzítő nélküli, önálló kamerával nincs kipróbálva.

## Mit tud?

- Magától megtalálja a rögzítőt a hálózaton.
- Magától felveszi az összes kamerát, akár 3, akár 10 van. Az új kamera később is magától megjelenik.
- A kép azonnal megjelenik kicsiben, és rögtön utána élesre (HD) vált. Koppintásra élőkép.
- Felismeri, mi mozgott: ember, jármű, állat, vagy semmi említésre méltó. Ez a saját gépeden fut, ehhez egyetlen kép sem megy el sehová.
- Képes értesítést küld a kiválasztott telefonokra, de csak akkor, ha senki nincs otthon.
- Az értesítések képeit egy hétig megőrzi, vagy ameddig szeretnéd, és tanul belőle, ha megmondod, mi volt rajtuk.
- Forgatja a forgatható kamerákat, és megjegyzi az állásaikat.
- Saját kártyák: állóképek, élőkép, és az értesítések képei.
- 12 nyelven tud: angol, magyar, német, francia, spanyol, olasz, portugál, holland, lengyel, cseh, szlovák, román. A Home Assistant nyelvét követi, a kártyán mást is választhatsz.

## Mi kell hozzá?

- Home Assistant **2026.11 vagy újabb**. Ebben már benne van a Marketplace, amiből ez települ, mást nem kell hozzá telepíteni.
- Egy ingyenes [GitHub](https://github.com/signup)-fiók. Telepítéskor a Home Assistant kérheti, hogy kapcsold össze vele.
- A rögzítő legyen bekapcsolva, és ugyanazon a hálózaton, mint a Home Assistant. A K8510-W típussal van kipróbálva, de a hasonlókkal is mennie kell.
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

## A kártyák

Az irányítópulton: **Szerkesztés → Kártya hozzáadása**. Válassz ki egy kamerát, és alatta fel is ajánlja a „EseeCloud Camera” kártyát. A „Kártya szerint” fülön is megtalálod, ha rákeresel: *eseecloud*.

A kártya beállításánál kipipálod, melyik kamera legyen rajta. Többet is választhatsz, átnevezheted és sorba rakhatod őket. Ha telepítés után nem látod a kártyát, frissítsd az oldalt, telefonon zárd be és nyisd meg újra az alkalmazást.

Még kettőt találsz, ha rákeresel: *eseecloud*:

- **EseeCloud Camera, élő:** egyből élőképet mutat, koppintás nélkül. Csak addig megy, amíg látszik. Az élőkép jóval több adatot használ, mint az állókép, mobilneten ezzel számolj.
- **EseeCloud Camera, mozgások:** az értesítések vagy az összes mozgás képei, napok szerint.

## Értesítés a telefonodra

**Beállítások → Eszközök és szolgáltatások → EseeCloud Camera → fogaskerék → Értesítés a telefonokra.** Itt kiválaszthatod:

- **Kinek szóljon.** A telefonokon legyen rajta a Home Assistant alkalmazás.
- **Ki miatt hallgasson.** Személyek, telefonok, autók, vagy egy saját kapcsoló. Amíg bármelyik otthon van, nem jön értesítés. Ha nem az otthonodról van szó, annak a helynek a zónáját válaszd.
- **Mire szóljon:** ember, jármű, állat.
- **Melyik kamera szóljon,** és melyik van bent a házban. A bentiek csak emberre szólnak, háziállatra nem.
- **Halk üzenet, ha nem ismer fel embert.** Ha valami mozog, de embert nem ismer fel, hang nélküli értesítés hozza a képet, hogy magad nézhesd meg.
- **Meddig őrizze meg a képeket:** a semeddigtől egy hónapig. A saját gépeden maradnak, a biztonsági mentésbe nem kerülnek.
- **A néma mozgások képeit is őrizze meg** (alapból kikapcsolva). Ilyenkor minden mozgás képe megmarad, akkor is, ha valaki otthon van, vagy némítva van, és a „mozgások” kártyán választhatsz, hogy mindet lásd, vagy csak amiről értesített. Így taníthatod meg neki, amit nem vett észre. A benti kamera ilyenkor a háziakról is őriz képet.

Ismerős jár ott? Némítsd el 1 vagy 3 órára az értesítés gombjaival vagy a kártyán. A némítás mindenkinél érvényes, és bárki feloldhatja. A kártyán az is látszik, miért hallgat, például „Nem jelez, otthon van: Anna”, így kiderül, ha egy telefon tévesen otthon maradt.

Saját automatizmushoz ott van az `eseecloud_nvr.mute` és az `eseecloud_nvr.unmute` művelet, meg egy érzékelő, amelynek az állapota `active`, `muted` vagy `home`.

*Ez kényelmi funkció, nem riasztó: a felismerés elnézhet valakit, és az értesítés késhet.*

## Tanítás

Bökj egy képre a „mozgások” kártyán, és válaszolj: **Mi volt ez?** Ember, jármű, állat vagy semmi. Nem kötelező, de segít:

- Ha egy kameránál sokszor elnézi az embert, ott érzékenyebb lesz; ha sokszor téved, szigorúbb.
- Ha azt mondod: „semmi”, például egy embernek látszó kabátra, azt a helyet legközelebb kihagyja. Akit tisztán lát, arról ott is szól.

Kameránként külön tanul, csak nálad, és semmit nem küld el sehová. Ugyanarra a válaszra újra bökve visszavonod.

## A kamera forgatása

Bökj egy kamerára a kártyán, aztán az élőképre: megjelennek a nyilak. Újabb bökésre eltűnnek. A nyilakra röviden bökve kicsit fordul, nyomva tartva folyamatosan. A **+ Mentés** megjegyzi, merre néz most. Az elmentett állást nyomva tartva törölheted.

Útban vannak a nyilak? A közepüknél fogva húzd át őket egy másik sarokba. Minden telefon és gép a sajátját jegyzi meg.

## Ha valami nem megy

| Mit látsz? | Mit tegyél? |
|---|---|
| Nem találja a rögzítőt | Add meg kézzel a címét. A routered listájában vagy a rögzítő hálózati beállításainál találod. |
| Rossz a jelszó | A rögzítő eszközjelszava kell, nem az EseeCloud-fióké. |
| Egy kamera nem elérhető | A rögzítő nem látja a kamerát. Nézd meg, van-e áram alatt. |
| Nem jön értesítés | Nézd meg a kártyát: kiírja, ha némítva van, vagy ha valaki otthon van. Nézd meg azt is, hogy a Home Assistant alkalmazás küldhet-e értesítést. |
| Homályos marad a kép | A rögzítő épp nem tud éles képet adni, például mert más is nézi. Kb. egy perc múlva magától újra próbálja. |

Az élőkép normál minőségben indul. A fölötte lévő **HD** gomb élesre váltja, amíg nézed; ehhez többszörös adatforgalom kell, és a gépedet is jobban terheli.

A szokásos képminőséget ugyanennél a fogaskeréknél, a „Kép és mozgás” alatt változtathatod meg. A felismerés is ott kapcsolható ki.

## Amit jó tudni

- Csak a rögzítővel beszél, a saját hálózatodon belül. Beállítást nem módosít rajta, csak a forgatható kamerák elmentett állásait.
- Az értesítés úgy megy, mint a Home Assistant alkalmazás minden értesítése: az Apple vagy a Google szerverén át. A képet a telefonod a saját Home Assistantodról tölti le.
- Az ilyen rögzítők gyengén titkosítják a jelszavukat, ezért olyat használj hozzá, amit máshol nem.

## Köszönet

A videó protokollja: [dooxlait/hiseeu-kp2p](https://github.com/dooxlait/hiseeu-kp2p), a rögzítő HTTP-felülete: [meust3/home-assistant-jooan-nvr](https://github.com/meust3/home-assistant-jooan-nvr) (mindkettő MIT). A felismerés a Megvii [YOLOX-Tiny](https://github.com/Megvii-BaseDetection/YOLOX) modellje (Apache 2.0), nyilvános képeken tanítva. Az EseeCloudhoz hivatalosan nincs köze.
