# JustSmart Updater v1.1.0

## Neu

- Installiert und aktualisiert den JustSmart Building Manager über eine eigene Home-Assistant-Update-Entität.
- Proprietärer Building-Manager-Quellcode bleibt außerhalb des öffentlichen HACS-Repositories.
- Lizenzprüfung für Karten- und Building-Manager-Pakete.
- SHA256-Prüfung vor jeder Installation.
- Sichere ZIP-Prüfung gegen Pfadmanipulationen und unvollständige Pakete.
- Atomarer Austausch der Integration mit automatischem Backup.
- Vorhandene manuelle Building-Manager-Installationen werden erkannt.
- Home Assistant zeigt nach der Installation einen notwendigen Neustart an.

## Installation

HACS aktualisiert weiterhin nur den öffentlichen JustSmart Updater. Danach erscheint am JustSmart-Updater-Gerät die neue Update-Entität „Building Manager“. Über diese Entität wird die lizenzierte Integration installiert oder aktualisiert.
