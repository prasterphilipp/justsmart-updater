# JustSmart Updater v1.1.1

Sicherheits- und Stabilitätsupdate für die Building-Manager-Verteilung:

- Produktberechtigungen werden explizit pro Lizenz geprüft.
- Nicht freigeschaltete Produkte beeinflussen Cards-Updates nicht.
- Download-Adressen müssen zum konfigurierten HTTPS-Update-Server gehören.
- Weiterleitungen werden beim lizenzierten Download abgelehnt.
- Downloadgröße wird begrenzt und gegen das Manifest geprüft.
- Building-Manager-Pakete werden zusätzlich auf doppelte Pfade, Backslashes, Spezialdateien und gültige Python-Syntax geprüft.
- Building-Manager-Downloads werden mit `Cache-Control: private, no-store` ausgeliefert.
