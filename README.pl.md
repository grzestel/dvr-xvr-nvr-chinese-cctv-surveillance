# DVR/XVR/NVR Chinese CCTV Surveillance – integracja Home Assistant

🇬🇧 [English README](README.md)

Natywna integracja dla rejestratorów i kamer XiongMai („Sofia”, aplikacja XMEye / CMS), zbudowana na protokole z projektu **sofiactl**. Rozmawia z urządzeniem bezpośrednio przez port CMS (domyślnie **34567**), bez Perla, MQTT i serwera alarmów.

<p align="center"><img src="docs/images/recorder.png" alt="Ilustracja małego rejestratora CCTV (DVR/NVR) ze złączami VGA, HDMI, RJ45, USB i DC 12V" width="600"></p>

> [!NOTE]
> **Na podstawie [sofiactl](https://gitlab.com/667bdrm/sofiactl) autorstwa 667bdrm** ([GitLab](https://gitlab.com/667bdrm/sofiactl), [kopia na GitHubie](https://github.com/667bdrm/sofiactl)).
> Cała wiedza o protokole użyta w tej integracji — format pakietów, hash hasła MD5-Sofia, numery komunikatów, kody błędów, komendy alarmów, snapshotu, PTZ, restartu i ustawiania czasu — pochodzi z tego projektu. Ta integracja to jego port do Pythona (asyncio) dla Home Assistanta. Podziękowania dla autora i współtwórców sofiactl!

## Co daje

| Encja | Opis |
|---|---|
| `camera.*` (na kanał) | Podgląd (snapshot OPSNAP) i strumień wideo RTSP |
| `binary_sensor.*_ruch` | Ruch na kanale – **push** z urządzenia (natychmiast) |
| `binary_sensor.*_wykrycie_osoby` | Detekcja człowieka (włączasz w opcjach) |
| `binary_sensor.*_utrata_obrazu` | Brak sygnału z kamery (włączasz w opcjach) |
| `binary_sensor.*_nagrywanie` | Czy kanał nagrywa (włączasz w opcjach) |
| `sensor.*_dysk_*` | Pojemność, wolne miejsce, zajętość dysku |
| `sensor.*_ostatnie_uruchomienie` | Ostatnie uruchomienie / restart rejestratora, odczytane z jego dziennika zdarzeń (sprawdzane co 6 godzin, ostatnie 365 dni). Puste, jeśli dziennik nie ma takiego wpisu |
| `sensor.*_laczny_czas_pracy` | Łączny czas pracy rejestratora, np. `4 lata 3 miesiące 2 dni 18 godzin 30 minut`; przeliczany raz dziennie; lata/miesiące/dni/godziny/minuty i łączna liczba dni w atrybutach |
| `sensor.*_rozdzielczosc_*` (na kanał) | Rozdzielczość strumienia głównego i sub, **tylko odczyt**; w atrybutach klatki/s, bitrate, kodek, tryb bitrate, jakość, GOP |
| `switch.*_ptz` (na kanał) | Włącza sterowanie PTZ dla kanału (domyślnie wył.) |
| `button.*_ptz_*`, `button.*_preset_*` | Przyciski PTZ: góra, dół, lewo, prawo, przybliż, oddal, ostrość, presety 1–4 – tylko dla kanałów z włączonym PTZ |
| `number.*_predkosc_ptz`, `number.*_czas_ruchu_ptz` | Prędkość (1–8) i czas jednego ruchu (s) dla przycisków PTZ |
| `button.*_uruchom_ponownie` | Restart rejestratora |
| `button.*_synchronizuj_czas` | Ustawia zegar urządzenia na czas Home Assistanta |

Każdy kanał rejestratora wielokanałowego to osobne urządzenie w HA (nazwa = tytuł kanału z DVR), podpięte pod rejestrator.

Dodatkowo:
- **zdarzenie `sofia_dvr_alarm`** dla każdego alarmu z urządzenia (`channel`, `event`, `status`, `start_time`, `raw`) – przydatne w automatyzacjach na inne typy alarmów (np. `VideoBlind`, `LocalAlarm`);
- **usługa `sofia_dvr.ptz`** – obrót/zoom/ostrość i presety dla kamer PTZ.

## Co nowego – historia zmian

### 1.5.1
- Naprawiony błąd w logu „Unexpected error fetching … data” (`AttributeError: 'NoneType' object has no attribute 'write'`), gdy rejestrator zrywa połączenie w trakcie zapytania, np. przy nocnym automatycznym restarcie. Integracja traktuje to teraz jak zwykłe rozłączenie i po cichu łączy się ponownie.

### 1.5.0
- Nowy czujnik **Ostatnie uruchomienie**: data ostatniego restartu lub włączenia rejestratora, odczytana z jego dziennika zdarzeń (tylko odczyt, sprawdzane co 6 godzin, ostatnie 365 dni).
- **Diagnostyka** zawiera podsumowanie dziennika zdarzeń: typy wpisów i 60 najnowszych wpisów, z zamaskowanymi adresami IP.

### 1.4.1
- Czujnik „Ostatnie uruchomienie” liczony z licznika pracy zastąpiony czujnikiem **Łączny czas pracy** (pole DeviceRunTime to licznik od nowości, a nie od ostatniego włączenia). Wartość w latach, miesiącach, dniach, godzinach i minutach, przeliczana raz dziennie. Stara encja jest usuwana automatycznie.

### 1.4.0
- **Ikona integracji** (`brand/icon.png`) widoczna w Home Assistant i Marketplace.
- **PTZ**: przełącznik *PTZ* na każdym kanale. Po włączeniu kanał dostaje przyciski (góra, dół, lewo, prawo, przybliż, oddal, ostrość, presety 1–4) oraz ustawienia *Prędkość PTZ* i *Czas ruchu PTZ*. Wyłączenie usuwa te encje.
- Zapisanie opcji nie kasuje już ustawień zrobionych przełącznikami PTZ.

### 1.3.1
- **Pobierz diagnostykę**: odczyt ustawień kodowania i kanałów IP z rejestratora, z ukrytymi hasłami, adresami IP i numerami seryjnymi.

### 1.3.0
- Czujniki **Rozdzielczość – strumień główny / sub** na każdym kanale (klatki/s, bitrate, kodek, tryb bitrate, jakość, GOP w atrybutach). Tylko odczyt, z opcją wyłączenia.

### 1.2.0
- Opcje **Kamera – strumień główny** i **Kamera – strumień dodatkowy / sub**: jedna lub obie kamery na kanał (`camera.<kanał>` i `camera.<kanał>_sub`). Zastępują dawny wybór jednego strumienia (stare ustawienie jest przenoszone).

### 1.1.2
- Naprawione tworzenie kamer w Home Assistant 2026.12 i nowszym (kanały podpinane pod rejestrator nowym sposobem).
- Usunięta funkcja wycofywana w HA 2026.12.
- Dopisane źródło sofiactl na GitLabie.

### 1.1.1
- Naprawiony błąd „formatjs MISSING_VALUE” pod polem szablonu adresu RTSP w opcjach.

### 1.1.0
- Opcje włączania i wyłączania: czujników ruchu, alarmów push, odpytywania ruchu (z interwałem), wykrycia osoby, utraty obrazu i nagrywania.

### 1.0.0
- Pierwsza wersja: konfiguracja przez interfejs, kamery (zdjęcia i RTSP), ruch z alarmów push, czujniki dysku, przyciski restartu i synchronizacji czasu, usługa PTZ, zdarzenie `sofia_dvr_alarm`.

## Wszystkie możliwości – co i gdzie ustawisz

### Nazwy kanałów
- **Automatycznie z rejestratora:** każdy kanał dostaje tytuł ustawiony w DVR/NVR (np. `D07`, `Brama`). Kanał bez tytułu nazywa się **Kanał N**.
- **Zmiana nazwy w rejestratorze:** zmień tytuł kanału w menu rejestratora, przez jego stronę WWW albo w CMS/XMEye. Integracja odczyta nową nazwę przy kolejnym połączeniu (np. po restarcie HA albo przeładowaniu integracji).
- **Zmiana nazwy tylko w Home Assistant:** Ustawienia → Urządzenia i usługi → urządzenie kanału → ikona ołówka. Nazwa w rejestratorze się nie zmienia, a przy zmianie nazwy urządzenia HA zaproponuje też zmianę identyfikatorów encji.
- Integracja **nie zapisuje** nazw do rejestratora (tylko odczyt).

### Obraz i strumienie (Konfiguruj)
- **Kamera – strumień główny** (domyślnie wł.): kamera wysokiej jakości dla każdego kanału, `camera.<kanał>`.
- **Kamera – strumień dodatkowy / sub** (domyślnie wył.): kamera niskiej jakości, `camera.<kanał>_sub`. Zaznacz oba, żeby mieć dwie kamery na kanał (np. sub na dashboard, główny do powiadomień ze zdjęciem lub do Frigate). Musi być zaznaczony co najmniej jeden.
- **Włącz strumień wideo RTSP:** obraz na żywo. Po wyłączeniu zostają same zdjęcia (snapshoty).
- **Port RTSP:** domyślnie 554.
- **Szablon adresu RTSP:** wspólny dla wszystkich kanałów. Integracja sama podstawia adres rejestratora, port, login, hasło, numer kanału i strumień (zmienne w klamrach: host, port, username, password, channel – od 1, channel0 – od 0, stream – 0 główny, 1 sub). Zmieniaj go tylko, gdy Twój rejestrator używa innego formatu adresu.
- **Zdjęcie z kamery (snapshot):** pobierane prosto z rejestratora (OPSNAP). Jeśli firmware tego nie umie, integracja bierze klatkę ze strumienia RTSP.

### Parametry strumieni (tylko odczyt)
- Opcja **Czujniki rozdzielczości strumieni** (domyślnie wł.) tworzy na każdym kanale czujniki **Rozdzielczość – strumień główny** i **Rozdzielczość – sub** (sekcja Diagnostyka).
- W atrybutach: klatki na sekundę (`fps`), bitrate (`bitrate_kbps`), kodek (`codec`, H.264/H.265), tryb bitrate (`bitrate_control`, CBR/VBR), jakość, GOP, czy wideo i dźwięk są włączone.
- Odświeżane co 10 minut. Integracja **nigdy nie zmienia** tych ustawień. Rozdzielczość zmieniasz w rejestratorze albo w kamerze IP.
- Niektóre NVR nie podają tych danych dla kanałów IP. Wtedy czujniki się nie pojawiają.

### Ruch i alarmy (Konfiguruj)
- **Czujniki ruchu** (domyślnie wł.): `binary_sensor.<kanał>_ruch`.
- **Alarmy push z rejestratora** (domyślnie wł.): rejestrator sam zgłasza ruch, natychmiast. Wyłącz, jeśli wysyła błędne alarmy.
- **Odpytywanie ruchu bez push:** co ile sekund pytać o ruch, gdy push nie działa lub jest wyłączony (domyślnie 5 s, 0 = nie odpytuj).
- **Czujniki wykrycia osoby, utraty obrazu, nagrywania:** domyślnie wyłączone, włączasz każdy rodzaj osobno. Wykrycie osoby działa tylko z alarmami push.
- **Zdarzenie `sofia_dvr_alarm`:** każdy alarm z rejestratora (kanał, typ zdarzenia, Start/Stop, czas), do automatyzacji na inne typy alarmów.
- Ruch gaśnie sam po 5 minutach, jeśli rejestrator nie wyśle „Stop”.

### PTZ
- **Przełącznik PTZ** na każdym kanale (sekcja Konfiguracja kanału, domyślnie wył.).
- Po włączeniu na tym kanale pojawiają się przyciski: **góra, dół, lewo, prawo, przybliż, oddal, preset 1–4**, a także **ostrość bliżej/dalej** (domyślnie wyłączone w rejestrze encji).
- Ustawienia **Prędkość PTZ** (1–8) i **Czas ruchu PTZ** (sekundy jednego ruchu), zapamiętywane po restarcie.
- Usługa **`sofia_dvr.ptz`** do automatyzacji: wszystkie kierunki i skosy, zoom, ostrość, przysłona, przejście do presetu, zapis i usunięcie presetu.

### Rejestrator
- Czujniki **Dysk – pojemność / wolne miejsce / zajętość** (gdy jest dysk) i **Łączny czas pracy** (przeliczany raz dziennie).
- Przyciski **Uruchom ponownie** i **Synchronizuj czas** (ustawia zegar rejestratora na czas HA).
- Każdy kanał to osobne urządzenie „połączone przez” rejestrator.

### Połączenie i diagnostyka
- **Zmień połączenie** (Reconfigure): nowy adres, port, użytkownik lub hasło bez usuwania integracji.
- **Ponowne logowanie:** gdy rejestrator odrzuci hasło, HA sam poprosi o nowe.
- Automatyczne ponowne łączenie po zerwaniu połączenia.
- **Pobierz diagnostykę:** odczyt ustawień kodowania i kanałów IP z rejestratora, z ukrytymi hasłami, adresami IP i numerami seryjnymi. Dołącz ją do zgłoszenia, gdy coś nie działa.

### Czego integracja celowo nie robi
- Nie zmienia rozdzielczości, bitrate, nazw kanałów ani żadnej innej konfiguracji rejestratora (zapis konfiguracji potrafi uszkodzić ustawienia).
- Nie formatuje dysku, nie importuje konfiguracji, nie aktualizuje firmware, nie włącza telnetu.
- Nie odtwarza nagrań z dysku rejestratora.

## Cheap Chinese DVRs, NVRs and IP cameras on HiSilicon chips (XiongMai Sofia)

### ✅ Przetestowane z tą integracją

| Urządzenie | Producent | Typ | Oprogramowanie | Sprawdzone |
|---|---|---|---|---|
| NBD8008R-PL | SMAR | NVR, 16 kanałów IP | V4.03.R11.345B1202.12001.130000.0000000 | Logowanie, 16 kanałów z nazwami z rejestratora, kamery ze strumieniem głównym i sub (obraz na żywo i zdjęcia), czujniki ruchu, sterowanie PTZ, czujniki dysku, łączny czas pracy, ostatnie uruchomienie z dziennika zdarzeń (Home Assistant 2026.12) |
| AHB7008T-MHV2 | SMAR | Rejestrator hybrydowy (HVR), 8 kanałów analogowych/AHD | V4.02.R11.00000140.12201.131100.00000 | Logowanie, 8 kanałów, kamery ze strumieniem głównym i sub, natychmiastowy ruch (alarmy push), czujniki rozdzielczości strumieni (np. 1080P / 720P / 650TVL główny, CIF sub, z klatkami/s i kodekiem), czujniki dysku, łączny czas pracy, ostatnie uruchomienie z dziennika zdarzeń (Home Assistant 2026.12) |

Czujniki rozdzielczości strumieni nie działają na NBD8008R-PL (NVR nie przechowuje ustawień kodowania swoich kamer IP), a na AHB7008T-MHV2 działają. PTZ nie był sprawdzany na AHB7008T-MHV2.

### ✅ Przetestowane z sofiactl

Sprzęt, który autor [sofiactl](https://github.com/667bdrm/sofiactl#tested-hardware) wymienia jako przetestowany. Był sprawdzany z sofiactl, a nie z tą integracją, ale używa tego samego protokołu, więc powinien działać.

| Device | Type | XiongMai board / firmware | Link |
|---|---|---|---|
| HJCCTV HJ-H4808BW | Hybrid DVR/NVR, 8 ch | Hi3520, MBD6304T | [AliExpress](http://www.aliexpress.com/item/Hybird-NVR-8chs-H-264DVR-8chs-onvif-2-3-Economical-DVR-8ch-Video-4-AUDIO-AND/1918734952.html) |
| PBFZ TCV-UTH200 | IP camera, 2 MP | Hi3518, 50H20L_S39 | [AliExpress](http://www.aliexpress.com/item/Free-shipping-2014-NEW-IP-camera-CCTV-2-0MP-HD-1080P-IP-Network-Security-CCTV-Waterproof/1958962188.html) |
| SANNCE 4CH 1080P PoE NVR | NVR, 4 ch PoE | NBD6904T-F | [Amazon UK](https://www.amazon.co.uk/gp/product/B017DCMB22) |
| 3516EV200 + SC4239P module | IP camera module | IVG85HF30PS-S | [AliExpress](https://www.aliexpress.com/item/4000062673175.html) |
| Sony IMX307 + 3516EV200 module | IP camera module | IVG-85HF20PYA-S | [AliExpress](https://www.aliexpress.com/item/32961415959.html) |
| USAFEQLO USA-IPT-Y307/335 | IP camera | NRW4X-5274P-5X, XM530_80X50_8M | [AliExpress](http://www.aliexpress.com/item/4000078604009.html) |
| GS-2AD178WTCMF / GS-2AD21WTC | IP camera | 50X20-WG, XM530_50X20-WG_8M | [AliExpress](https://www.aliexpress.com/item/4001221668994.html) |
| ANBIUX 3MP Outdoor IP Camera | IP camera, 3 MP | R80X30-PQL, XM530_R80X30-PQL_8M | [AliExpress](https://www.aliexpress.com/item/4000669887458.html) |

Ogólnie: prawie każde urządzenie, które działa z aplikacją **XMEye** / **iCSee** albo programem **CMS** i odpowiada na porcie TCP **34567**, powinno być obsługiwane. Wiele rejestratorów i kamer bez marki z AliExpress, Allegro czy Amazona ma w środku elektronikę XiongMai.

### ⚠️ Nieprzetestowane — prawdopodobnie zgodne

**Żadne z poniższych urządzeń nie było testowane ani z tą integracją, ani z sofiactl.** To sprzęt XiongMai wymieniany przez pokrewne projekty i raporty bezpieczeństwa, więc najpewniej używa tego samego protokołu Sofia — ale bez gwarancji. Jeśli sprawdzisz któreś z nich, zgłoś wynik w issue.

| Model / płyta | Typ | Gdzie wymieniony | Status |
|---|---|---|---|
| NBD6804T-F (Hi3520DV200) | DVR | Sprawdzony z [python-dvr](https://github.com/OpenIPC/python-dvr) | ⚠️ Nieprzetestowane |
| NBD6808T-PL | NVR | NVR XiongMai wymieniony w [CVE-2022-45045](https://www.speedguide.net/port.php?port=34567) | ⚠️ Nieprzetestowane |
| HI3516EV300_85H50AI | Płyta kamery IP | Przykład w [python-dvr](https://github.com/OpenIPC/python-dvr) | ⚠️ Nieprzetestowane |
| HI3516CV300 | Płyta kamery IP | Przykład firmware w [python-dvr](https://github.com/OpenIPC/python-dvr) | ⚠️ Nieprzetestowane |
| GK7201V200 | Płyta kamery IP (Goke) | Wersja firmware wymieniona w [python-dvr](https://github.com/OpenIPC/python-dvr) | ⚠️ Nieprzetestowane |
| IVG-HP200S-SE / -AE, IVG-HP201Y-SE / -AE, IVG-HP203Y-SE / -AE, IVG-HP500NR-AE | Moduły kamer z analizą obrazu | Lista firmware XiongMai ([securitycamcenter.com](https://securitycamcenter.com/?p=5280)) | ⚠️ Nieprzetestowane |
| IPG-53M10F-B | Moduł kamery panoramicznej | Lista firmware XiongMai ([securitycamcenter.com](https://securitycamcenter.com/?p=5280)) | ⚠️ Nieprzetestowane |

**Marki OEM** — według [SEC Consult](https://sec-consult.com/blog/detail/millions-of-xiongmai-video-surveillance-devices-can-be-hacked-via-cloud-feature-xmeye-p2p-cloud) te firmy sprzedają sprzęt XiongMai pod własną nazwą (⚠️ **nieprzetestowane**, i nie każdy produkt tych marek ma w środku XiongMai):

9Trading, Abowone, AHWVSE, ANRAN, ASECAM, Autoeye, AZISHN, A-ZONE, BESDER / BESDERSEC, BESSKY, Bestmo, BFMore, BOAVISION, BULWARK, CANAVIS, CWH, DAGRO, datocctv, DEFEWAY, digoo, DiySecurityCameraWorld, DONPHIA, ENKLOV, ESAMACT, ESCAM, EVTEVISION, Fayele, FLOUREON, Funi, GADINAN, GARUNK, HAMROL, HAMROLTE, Highfly, Hiseeu, HISVISION, HMQC, IHOMEGUARD, ISSEUSEE, iTooner, JENNOV, Jooan, Jshida, JUESENWDM, JUFENG, JZTEK, KERUI, KKMOON, KONLEN, Kopda, Lenyes, LESHP, LEVCOECAM, LINGSEE, LOOSAFE, MIEBUL, MISECU, Nextrend, OLOEY, OUERTECH, QNTSQ, SACAM, SANNCE, SANSCO, SecTec, Sifvision / sifsecurityvision, smar, SMTSEC, SSICON, SUNBA, Sunivision, Susikum, TECBOX, Techage, Techege, TianAnXun, TMEZON, TVPSii, Unique Vision, unitoptek, USAFEQLO, VOLDRELI, Westmile, Westshine, Wistino, Witrue, WNK Security Technology, WOFEA, WOSHIJIA, WUSONLUSAN, XIAO MA, XinAnX, xloongx, YiiSPO, YUCHENG, YUNSYE, zclever, zilnk, ZJUXIN, zmodo, ZRHUNTER

## Instalacja

### Marketplace (Home Assistant 2026.11 i nowsze)

Integracji nie ma jeszcze w katalogu Marketplace. Najszybciej przyciskiem poniżej — otwiera Twój Home Assistant i dodaje to repozytorium do Marketplace:

[![Otwórz Home Assistant i dodaj to repozytorium do Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=grzestel&repository=dvr-xvr-nvr-chinese-cctv-surveillance&category=integration)

Albo ręcznie:

1. **Ustawienia → Marketplace**
2. W prawym górnym rogu wybierz **Dodaj z linku** (Add from link)
3. Link GitHub: `https://github.com/grzestel/dvr-xvr-nvr-chinese-cctv-surveillance` (albo `grzestel/dvr-xvr-nvr-chinese-cctv-surveillance`) → **Dodaj**. Jeśli zapyta o typ, wybierz **Integracja**.
4. Otwórz **DVR/XVR/NVR Chinese CCTV Surveillance** i kliknij **Zainstaluj**.
5. Wejdź w **Ustawienia → Urządzenia i usługi → Dodaj integrację → DVR/XVR/NVR Chinese CCTV Surveillance** i wpisz adres rejestratora, port (34567), użytkownika i hasło.

   <img src="docs/images/add-integration.png" alt="Okno Dodaj urządzenie lub integrację: po wpisaniu xvr widać integrację DVR/XVR/NVR Chinese CCTV Surveillance z ikoną kamery" width="560">

   Po kliknięciu integracji pojawi się formularz:

   <img src="docs/images/config-flow.png" alt="Formularz dodawania rejestratora: adres IP, port CMS 34567, użytkownik, hasło, sposób wysyłania hasła MD5 (Sofia)" width="420">

> Przycisk „Dodaj integrację” działa dopiero **po** zainstalowaniu integracji. Wcześniej Home Assistant pokazuje błąd „Ta integracja nie obsługuje konfiguracji za pośrednictwem interfejsu użytkownika”.

### HACS (Home Assistant starszy niż 2026.11)

HACS → ⋮ → **Niestandardowe repozytoria** → `https://github.com/grzestel/dvr-xvr-nvr-chinese-cctv-surveillance`, typ **Integracja** → **Dodaj**, potem pobierz **DVR/XVR/NVR Chinese CCTV Surveillance** i zrestartuj Home Assistant.

### Ręcznie

1. Skopiuj katalog `custom_components/sofia_dvr` do `/config/custom_components/` (np. przez Samba / File editor / Studio Code Server).
2. Zrestartuj Home Assistant.
3. **Ustawienia → Urządzenia i usługi → Dodaj integrację → „DVR/XVR/NVR Chinese CCTV Surveillance”**.
4. Podaj IP, port (34567), użytkownika i hasło (puste, jeśli rejestrator go nie ma).

## Aktualizacja

1. Otwórz **Ustawienia → Marketplace** i wejdź w **DVR/XVR/NVR Chinese CCTV Surveillance**.
2. W menu ⋮ wybierz **Aktualizuj informacje** (Update information), żeby od razu sprawdzić GitHuba (inaczej Marketplace sprawdza sam, co jakiś czas).
3. Zainstaluj aktualizację i **zrestartuj Home Assistant** — aktualizacja zawsze wymaga restartu.

Zainstalowaną wersję widać w Marketplace (numer wydania albo skrót commita, np. `0efe57a`, gdy repozytorium nie ma wydań). Jeśli nowa funkcja się nie pojawia, sprawdź tam najpierw, czy aktualizacja na pewno się zainstalowała.

> **Dla autora repozytorium:** gdy repozytorium ma już choć jedno wydanie (release), Marketplace instaluje **tylko wydania**, a nie najnowszy kod z gałęzi `main`. Samo wgranie plików nie wystarczy. Przy każdej nowej wersji:
> 1. zmień `version` w `custom_components/sofia_dvr/manifest.json` i dopisz zmiany do `CHANGELOG.md`;
> 2. wgraj pliki na GitHuba i poczekaj, aż testy w zakładce **Actions** będą zielone;
> 3. **Releases → Draft a new release → tag `vX.Y.Z`** (taki sam numer jak w manifeście) **→ Publish release**.
>
> Dopiero wtedy Marketplace pokaże aktualizację. Zmiany tylko w README nie wymagają nowego wydania.

## Nazwy kanałów i encje

- Nazwy kanałów pochodzą z rejestratora. Kanał, który ma w DVR/NVR ustawiony tytuł (np. `D07`, `Brama`), dostaje tę nazwę; kanał bez tytułu nazywa się **Kanał N**. Zmień nazwy w rejestratorze, a integracja przejmie je przy kolejnym połączeniu — albo zmień nazwę urządzenia w Home Assistant ikoną ołówka.
- W rejestratorze wielokanałowym każdy kanał jest osobnym urządzeniem „połączonym przez” rejestrator. Przy domyślnych opcjach każdy kanał ma: **Ruch**, **kamerę – strumień główny** i przełącznik **PTZ**; do tego **kamerę sub**, jeśli jest włączona. Włączenie PTZ na kanale dodaje 12 przycisków i 2 ustawienia tylko na tym kanale.
- Samo urządzenie rejestratora ma czujniki dysku i łącznego czasu pracy oraz przyciski Uruchom ponownie i Synchronizuj czas.

## Opcje (Konfiguruj)

Czujniki – każdy rodzaj można włączyć lub wyłączyć dla wszystkich kanałów naraz. Wyłączone encje są usuwane z HA, a po ponownym włączeniu wracają z tymi samymi nazwami.

| Opcja | Domyślnie | Działanie |
|---|---|---|
| Czujniki ruchu | wł. | Encje ruchu na każdym kanale |
| Alarmy push z rejestratora | wł. | Rejestrator sam zgłasza ruch. Wyłączenie = ruch tylko z odpytywania |
| Odpytywanie ruchu bez push | 5 s | Co ile sekund pytać o ruch, gdy push nie działa lub jest wyłączony. `0` = nie odpytuj |
| Czujniki wykrycia osoby | wył. | Działa tylko z alarmami push |
| Czujniki utraty obrazu | wył. | Odświeżane co minutę lub z odpytywaniem |
| Czujniki nagrywania | wył. | j.w. |
| Czujniki rozdzielczości strumieni | wł. | Odświeżane co 10 minut; integracja nie zmienia ustawień kodowania |

Strumień wideo:

- Włączenie/wyłączenie strumienia RTSP i port RTSP (554).
- **Kamera – strumień główny** (domyślnie wł.): kamera wysokiej jakości dla każdego kanału (`camera.<kanał>`).
- **Kamera – strumień dodatkowy / sub** (domyślnie wył.): dodatkowa kamera niskiej jakości (`camera.<kanał>_sub`). Zaznacz oba, żeby każdy kanał miał dwie kamery.
- Szablon adresu RTSP. Domyślny (standard XMEye):
  `rtsp://{host}:{port}/user={username}&password={password}&channel={channel}&stream={stream}.sdp?real_stream`
  Zmienne: `{channel}` od 1, `{channel0}` od 0, `{stream}` 0 = główny, 1 = dodatkowy.

## Jak działa

- Jedna stała sesja z urządzeniem: logowanie (hash MD5-Sofia), keepalive, automatyczne ponowne łączenie po zerwaniu.
- Ruch: po zalogowaniu integracja włącza „GUARD”, więc rejestrator sam wysyła alarmy. Jeśli firmware tego nie obsługuje (albo push jest wyłączony w opcjach), integracja odpytuje stan pracy (`WorkState`) w ustawionym odstępie. Atrybuty `alarm_push` i `polling` czujnika ruchu pokazują, który tryb działa.
- Gdy urządzenie nie wyśle „Stop”, ruch gaśnie sam po 5 minutach.
- Snapshot: polecenie OPSNAP; jeśli firmware go nie zna, klatka jest pobierana ze strumienia RTSP (ffmpeg).

## Przykłady

Automatyzacja na ruch przy bramie:
```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.brama_ruch
    to: "on"
actions:
  - action: notify.mobile_app_telefon
    data:
      message: "Ruch przy bramie"
      data:
        image: /api/camera_proxy/camera.brama
```

Karta PTZ na dashboard (po włączeniu przełącznika **PTZ** na kanale 5; nazwy encji zależą od nazwy kanału):
```yaml
type: vertical-stack
cards:
  - type: picture-entity
    entity: camera.kanal_5
  - type: grid
    columns: 3
    square: false
    cards:
      - {type: button, entity: button.kanal_5_przybliz, show_state: false}
      - {type: button, entity: button.kanal_5_ptz_w_gore, show_state: false}
      - {type: button, entity: button.kanal_5_oddal, show_state: false}
      - {type: button, entity: button.kanal_5_ptz_w_lewo, show_state: false}
      - {type: button, entity: button.kanal_5_preset_1, show_state: false}
      - {type: button, entity: button.kanal_5_ptz_w_prawo, show_state: false}
      - {type: button, entity: button.kanal_5_preset_2, show_state: false}
      - {type: button, entity: button.kanal_5_ptz_w_dol, show_state: false}
      - {type: button, entity: button.kanal_5_preset_3, show_state: false}
```

PTZ z automatyzacji – obrót w lewo przez 1 s:
```yaml
action: sofia_dvr.ptz
target:
  entity_id: camera.brama
data:
  command: DirectionLeft
  duration: 1
```

Idź do presetu 2:
```yaml
action: sofia_dvr.ptz
target:
  entity_id: camera.brama
data:
  command: GotoPreset
  preset: 2
```

#### Wszystkie komendy `sofia_dvr.ptz`

| Komenda | Co robi | Używa |
|---|---|---|
| `DirectionUp` | Obrót w górę | `step`, `duration` |
| `DirectionDown` | Obrót w dół | `step`, `duration` |
| `DirectionLeft` | Obrót w lewo | `step`, `duration` |
| `DirectionRight` | Obrót w prawo | `step`, `duration` |
| `DirectionLeftUp` | Skos: w lewo i w górę | `step`, `duration` |
| `DirectionLeftDown` | Skos: w lewo i w dół | `step`, `duration` |
| `DirectionRightUp` | Skos: w prawo i w górę | `step`, `duration` |
| `DirectionRightDown` | Skos: w prawo i w dół | `step`, `duration` |
| `ZoomTile` | Przybliżenie (zoom in) | `step`, `duration` |
| `ZoomWide` | Oddalenie (zoom out) | `step`, `duration` |
| `FocusNear` | Ostrość bliżej | `step`, `duration` |
| `FocusFar` | Ostrość dalej | `step`, `duration` |
| `IrisLarge` | Otwarcie przysłony (jaśniejszy obraz) | `step`, `duration` |
| `IrisSmall` | Zamknięcie przysłony (ciemniejszy obraz) | `step`, `duration` |
| `GotoPreset` | Przejście do zapisanej pozycji (presetu) | `preset` |
| `SetPreset` | Zapis bieżącej pozycji jako preset | `preset` |
| `ClearPreset` | Usunięcie zapisanego presetu | `preset` |

Parametry:

| Parametr | Domyślnie | Zakres | Znaczenie |
|---|---|---|---|
| `command` | – (wymagany) | patrz wyżej | Co zrobić |
| `preset` | 0 | 0–255 | Numer presetu, tylko dla `GotoPreset`, `SetPreset`, `ClearPreset` |
| `step` | 5 | 1–8 | Prędkość ruchu |
| `duration` | 0,5 | 0,1–10 s | Ile trwa ruch, zanim integracja wyśle *stop* |

Komendy ruchu ruszają kamerą, czekają `duration` sekund i zatrzymują ją. Komendy presetów wykonują się raz. To, czy działa zoom, ostrość i przysłona, zależy od kamery. W NVR kanał musi mieć ustawiony protokół PTZ w rejestratorze, inaczej usługa zwróci błąd *PTZ protocol not set*.

Przykład – zapis bieżącej pozycji jako preset 3:
```yaml
action: sofia_dvr.ptz
target:
  entity_id: camera.brama
data:
  command: SetPreset
  preset: 3
```

#### Więcej przykładów PTZ

Skos w prawo i w górę, szybko (prędkość 8) przez 1,5 s:
```yaml
action: sofia_dvr.ptz
target:
  entity_id: camera.brama
data:
  command: DirectionRightUp
  step: 8
  duration: 1.5
```

Przybliżenie przez 2 s, powoli:
```yaml
action: sofia_dvr.ptz
target:
  entity_id: camera.brama
data:
  command: ZoomTile
  step: 2
  duration: 2
```

Oddalenie do szerokiego kadru (długi ruch):
```yaml
action: sofia_dvr.ptz
target:
  entity_id: camera.brama
data:
  command: ZoomWide
  duration: 6
```

Lekka korekta ostrości i rozjaśnienie obrazu:
```yaml
- action: sofia_dvr.ptz
  target:
    entity_id: camera.brama
  data:
    command: FocusFar
    duration: 0.3
- action: sofia_dvr.ptz
  target:
    entity_id: camera.brama
  data:
    command: IrisLarge
    duration: 0.5
```

Usunięcie presetu 4:
```yaml
action: sofia_dvr.ptz
target:
  entity_id: camera.brama
data:
  command: ClearPreset
  preset: 4
```

Automatyzacja: ruch przy furtce → kamera PTZ obraca się na preset 2, a po 2 minutach bez ruchu wraca na preset 1:
```yaml
alias: PTZ na furtkę przy ruchu
mode: restart
triggers:
  - trigger: state
    entity_id: binary_sensor.furtka_ruch
    to: "on"
actions:
  - action: sofia_dvr.ptz
    target:
      entity_id: camera.brama
    data:
      command: GotoPreset
      preset: 2
  - wait_for_trigger:
      - trigger: state
        entity_id: binary_sensor.furtka_ruch
        to: "off"
        for: "00:02:00"
  - action: sofia_dvr.ptz
    target:
      entity_id: camera.brama
    data:
      command: GotoPreset
      preset: 1
```

Skrypt: patrol po presetach 1–4, po 20 s na każdym (uruchamiaj np. w nocy z automatyzacji):
```yaml
alias: Patrol PTZ
mode: single
sequence:
  - repeat:
      for_each: [1, 2, 3, 4]
      sequence:
        - action: sofia_dvr.ptz
          target:
            entity_id: camera.brama
          data:
            command: GotoPreset
            preset: "{{ repeat.item }}"
        - delay: "00:00:20"
```

Automatyzacja: o 22:00 kamera wraca na preset 1 (pozycja nocna):
```yaml
alias: PTZ pozycja nocna
triggers:
  - trigger: time
    at: "22:00:00"
actions:
  - action: sofia_dvr.ptz
    target:
      entity_id: camera.brama
    data:
      command: GotoPreset
      preset: 1
```

Przycisk na dashboardzie, który wywołuje usługę bez przełącznika PTZ (np. „Furtka” = preset 2):
```yaml
type: button
name: Furtka
icon: mdi:door
tap_action:
  action: perform-action
  perform_action: sofia_dvr.ptz
  target:
    entity_id: camera.brama
  data:
    command: GotoPreset
    preset: 2
```

Przytrzymanie przycisku przesuwa dłużej (tap = krótki ruch, hold = długi):
```yaml
type: button
name: W lewo
icon: mdi:arrow-left-bold
tap_action:
  action: perform-action
  perform_action: sofia_dvr.ptz
  target:
    entity_id: camera.brama
  data:
    command: DirectionLeft
    duration: 0.3
hold_action:
  action: perform-action
  perform_action: sofia_dvr.ptz
  target:
    entity_id: camera.brama
  data:
    command: DirectionLeft
    duration: 2
```

## Diagnostyka

**Pobierz diagnostykę** (Ustawienia → Urządzenia i usługi → DVR/XVR/NVR Chinese CCTV Surveillance → ⋮) odczytuje z rejestratora ustawienia kodowania i kanałów IP (tylko odczyt; hasła, adresy IP i numery seryjne są ukryte). Dołącz ją do zgłoszenia, gdy coś nie działa z Twoim urządzeniem.

```yaml
logger:
  logs:
    custom_components.sofia_dvr: debug
```

## Uwagi

- Celowo **nie** ma tu niebezpiecznych komend z sofiactl (format dysku, import konfiguracji, aktualizacja firmware, telnet, ConfigSet).

## Autor źródła i licencja

- **Autor oryginalnej implementacji protokołu:** 667bdrm — [sofiactl na GitLabie](https://gitlab.com/667bdrm/sofiactl) (także na [GitHubie](https://github.com/667bdrm/sofiactl)), Copyright © 2014–2021 667bdrm, podwójna licencja GPL-2.0 / komercyjna.
- sofiactl sam wymienia jako źródła wiedzy o protokole: [mondwan/cpp-surveillance-cli](https://github.com/mondwan/cpp-surveillance-cli), [charmyin/IPCTimeLapse](https://github.com/charmyin/IPCTimeLapse), [tothi/pwn-hisilicon-dvr](https://github.com/tothi/pwn-hisilicon-dvr) (hash hasła), [NeiroNx/python-dvr](https://github.com/NeiroNx/python-dvr), [OpenIPC/camerasrnd](https://github.com/OpenIPC/camerasrnd).
- Ta integracja jest utworem zależnym od sofiactl i jest udostępniana na licencji **GPL-2.0** (pliki [LICENSE](LICENSE) i [NOTICE](NOTICE)).
