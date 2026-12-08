# JustSmart Updater v1.3.0

Zusätzliche lizenzierte Karten-Pakete werden unterstützt, als erstes **Innovolt Cards**.

- Neue Update-Entität „Innovolt Cards“ (`update.justsmart_updater_innovolt_cards`), erscheint nur bei freigeschalteter Lizenz.
- Installation nach `/config/www/innovolt/innovolt-cards.js` (SHA256-geprüft, atomarer Austausch, die letzten 5 Backups in `www/innovolt/backups/`).
- Eigene Lovelace-Ressource `/local/innovolt/innovolt-cards.js?v=<Version>` wird automatisch angelegt bzw. aktualisiert; Duplikate werden entfernt. Die JustSmart-Cards-Ressource bleibt unberührt.
- Kein Neustart nötig – Dashboard neu laden genügt.
- JustSmart Cards, Building Manager und SKB-MAX unverändert.
