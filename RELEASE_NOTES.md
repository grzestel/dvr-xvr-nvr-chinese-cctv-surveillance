# Release notes – v1.5.1

Tag: `v1.5.1` · Title: `1.5.1`


### Fixed
- An *Unexpected error fetching … data* entry (`AttributeError: 'NoneType' object has no attribute 'write'`) was logged when the recorder dropped the connection while a request was waiting, e.g. during its nightly auto-reboot. The integration now treats this as a normal disconnect and reconnects quietly.

### Poprawione
- Błąd w logu „Unexpected error fetching … data” (`AttributeError: 'NoneType' object has no attribute 'write'`), gdy rejestrator zrywał połączenie w trakcie zapytania, np. przy nocnym automatycznym restarcie. Integracja traktuje to teraz jak zwykłe rozłączenie i po cichu łączy się ponownie.

### Update / Aktualizacja
Marketplace → DVR/XVR/NVR Chinese CCTV Surveillance → ⋮ → Update information → install → restart Home Assistant.

Full history / pełna historia: [CHANGELOG.md](https://github.com/grzestel/dvr-xvr-nvr-chinese-cctv-surveillance/blob/main/CHANGELOG.md)
