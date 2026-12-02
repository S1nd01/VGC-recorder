# Test di accettazione (da eseguire su Android reale)

- Rifiuto consenso: nessun file e nessuna registrazione.
- Consenso: servizio visibile, passaggio a Champions, video acquisito senza audio.
- Stop dalla notifica: MP4 finalizzato e riproducibile, una voce nell'archivio.
- Stop dal sistema: chiusura del servizio e finalizzazione del file se possibile.
- Sessione troppo breve / errore codec: nessun MP4 non valido in archivio.
- Due sessioni consecutive: consenso richiesto nuovamente e file distinti.
- Eliminazione: richiesta di conferma e rimozione dall'archivio.
- Verificare orientamento landscape di Champions, notifiche negate, rotazione e schermate protette.

## v0.2
- Negare / concedere il permesso overlay; nessun avvio senza autorizzazione.
- Mostrare, trascinare e chiudere widget prima e durante la registrazione; chiudere non arresta la cattura.
- Avviare da widget, tile, app; annullare il consenso senza avviare il registratore.
- Stop da widget, tile e notifica; verificare stato e timer coerenti, file riproducibile.
- Verificare su Android 10, 13, 14 e 15+ dove disponibili; permessi notifiche e restrizioni OEM.
- Verificare con Champions in landscape, selezione singola app e cattura schermo intero; nessun aggiramento di protezioni.
