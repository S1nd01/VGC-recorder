# VGC-recorder

App esterna a Pokémon Champions che consente di registrare partite e avere review dei match.

## Android 0.2.0-alpha
Prototipo Kotlin nativo, non affiliato a Nintendo, Pokémon o Smogon.

- Android Studio, JDK 17, Android SDK 35 e Gradle 8.9.
- Il Gradle Wrapper non è ancora incluso: configurare Gradle 8.9 nell'IDE oppure eseguire `gradle wrapper --gradle-version 8.9`.
- Aprire il progetto, sincronizzare Gradle e avviare app su Android 10 o successivo.
- Avviare la registrazione, concedere il consenso Android, aprire o selezionare Champions, terminare dalla notifica o dall'app e aggiornare l'archivio.

## Stato
Sorgenti per MediaProjection, servizio in primo piano, registrazione MP4 locale senza audio, elenco, riproduzione ed eliminazione. Interfaccia Android Views provvisoria.
Non compilato né testato su dispositivo; codec, orientamento e cattura di Champions da validare. Non aggira protezioni dello schermo. Su Android 14+ ogni sessione richiede consenso.
I video restano nello spazio privato dell'app e vengono eliminati con la disinstallazione. Nessun caricamento online.
Widget flottante opzionale e TileService aggiunti; entrambi richiedono test su dispositivo. OCR, replay strutturato, damage calculator e AI coach non ancora implementati.

Vedere docs/acceptance.md e docs/roadmap.md.

## Controlli rapidi
- Aprire l'app, abilitare il widget, concedere il permesso di sovrapposizione e premere nuovamente Abilita. Trascinare REC per spostarlo, toccare per avviare/terminare, × per nascondere (non interrompe il match).
- Aggiungere VGC Recorder modificando le impostazioni rapide di Android. Il consenso di sistema rimane obbligatorio a ogni nuova sessione.
- Se Champions nasconde il widget, usare il tile o la notifica di registrazione. La cattura dell'intero display può includere il widget e notifiche; preferire la cattura della sola app quando disponibile.
- L'activity di consenso è landscape per il caso Champions. Dimensionamento durante rotazione, codec, avvio da overlay e supporto OEM non validati. L'overlay usa un foreground service specialUse, da valutare prima di un'eventuale distribuzione Play Store.
