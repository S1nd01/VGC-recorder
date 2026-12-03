# VGC-recorder

App esterna a Pokémon Champions che consente di registrare partite e avere review dei match.

## Android 0.9.1-beta
Prototipo Kotlin nativo, non affiliato a Nintendo, Pokémon o Smogon.

- Android Studio, JDK 17, Android SDK 35 e Gradle 8.9.
- Il Gradle Wrapper non è ancora incluso: configurare Gradle 8.9 nell'IDE oppure eseguire `gradle wrapper --gradle-version 8.9`.
- Aprire il progetto, sincronizzare Gradle e avviare app su Android 10 o successivo.
- Avviare la registrazione, concedere il consenso Android, aprire o selezionare Champions, terminare dalla notifica o dall'app e aggiornare l'archivio.

## Stato
Sorgenti per MediaProjection, servizio in primo piano, registrazione MP4 locale senza audio, elenco, riproduzione ed eliminazione. Interfaccia Android Views provvisoria.
v0.6 compilata e provata su un dispositivo Android; le modifiche 0.7 richiedono una nuova build e validazione. Non aggira protezioni dello schermo. Su Android 14+ ogni sessione richiede consenso.
I video restano nello spazio privato dell'app e vengono eliminati con la disinstallazione. Nessun caricamento online.
Widget flottante opzionale e TileService aggiunti; entrambi richiedono test su dispositivo. OCR sperimentale e registro JSON aggiunti. Replay con video e revisione manuale aggiunto. Damage calculator a scenari manuali e report post-partita aggiunti; coach a regole aggiunto (non ML).

Vedere docs/acceptance.md e docs/roadmap.md.

## Controlli rapidi
- Aprire l'app, abilitare il widget, concedere il permesso di sovrapposizione e premere nuovamente Abilita. Trascinare REC per spostarlo, toccare per avviare/terminare, × per nascondere (non interrompe il match).
- Aggiungere VGC Recorder modificando le impostazioni rapide di Android. Il consenso di sistema rimane obbligatorio a ogni nuova sessione.
- Se Champions nasconde il widget, usare il tile o la notifica di registrazione. La cattura dell'intero display può includere il widget e notifiche; preferire la cattura della sola app quando disponibile.
- L'activity di consenso è landscape per il caso Champions. Dimensionamento durante rotazione, codec, avvio da overlay e supporto OEM non validati. L'overlay usa un foreground service specialUse, da valutare prima di un'eventuale distribuzione Play Store.

## Analisi post-partita
Selezionare un match registrato e scegliere Analizza / registro, quindi Analizza video. WorkManager esegue OCR locale con ML Kit incluso, un frame ogni secondo, regole sperimentali italiano/inglese. Il registro mostra switch, KO, mosse e osservazioni HP testuali, se leggibili; esportazione JSON via Android. Tutti gli eventi richiedono revisione. Turni mancanti non vengono inventati; un turno visto prima viene marcato last_seen. Non sono ancora implementati riconoscimento grafico delle barre HP, validazione dei nomi, associazione automatica del bersaglio o calcolo automatico del danno da OCR. Campionamento e deduplicazione possono perdere azioni rapide o ripetute; log storici sovrapposti possono generare falsi positivi. Analisi manualmente avviata, non durante la partita. I worker standard possono essere interrotti dal sistema (in particolare analisi lunghe); riprovare con video brevi. Test su registrazioni Champions indispensabili. Esportazione esplicita, nessun invio video al server.

## Replay 0.4
Dal registro aprire Replay / correggi eventi. Navigazione per turno, filtri, seek video, aggiunta/modifica/conferma/eliminazione eventi e salvataggio JSON. Le squadre attive mostrate sono soltanto quelle ricostruite da eventi confermati e lato esplicito, non una simulazione completa. Rianalizzare sovrascrive le correzioni. Test Android ancora necessari.

## Damage calculator 0.5
Prima della build Android: installare Node 22, eseguire npm install e npm run build dentro damage-engine. npm test verifica il motore e le meccaniche SP. La CI esegue questi passaggi prima di Gradle. Motore @smogon/calc 0.12.0 MIT, modalità generation 0, bundle locale; nessuna richiesta di rete dal calcolatore. Dal replay scegliere una mossa e Scenario danno, inserire manualmente i set e condizioni (JSON), calcolare e salvare. I risultati sono condizionali; niente deduzione automatica del set, controllo regolamento/roster, traduzione nomi, ricostruzione automatica campo o probabilità multi-hit. HP osservati opzionali in punti assoluti tramite observedBeforeHP/observedAfterHP; KO chance semplice condizionata al colpo. Calcolo e APK non verificati. Fonte: https://github.com/smogon/damage-calc.

## Battle Report 0.6
Aprire Analizza / registro → Report post-partita. Il report viene ricalcolato dai dati locali a ogni apertura: copertura del registro, KO per lato, switch in/out separati, mosse e turni con KO da rivedere. Solo gli eventi confermati contribuiscono ai conteggi; il report non deduce il risultato della partita. Gli scenari danno sono condizionali e associati al contenuto dell'evento originale (timestamp, turno, tipo, Pokémon, mossa, bersaglio, lato, HP); se modificato, mancante o ambiguo, lo scenario non è utilizzato nella revisione corrente. L'associazione non prova la correttezza dei set o del danno osservato. Esportazione TXT via selettore Android; JSON degli eventi disponibile dal registro. Nessun coaching live o AI. Test unitari aggiunti ma build e test end-to-end da verificare.

## UI 0.6.1
Temi nativi automatici Poké Ball (chiaro) e Ultra Ball (scuro), secondo impostazione Android. Insets per status/navigation bar, card eventi con timestamp mm:ss, stato revisione, colori per tipo, progress bar e report a sezioni. Nessuna modifica al motore OCR o al calcolo danni. Test visivi e build sul dispositivo da ripetere.

## 0.7 — riconoscimento e coach
0.6.2: normalizzazione mirata di un insieme limitato di mosse e deduplicazione, lato avversario solo da prefisso esplicito, assegnazione manuale del turno per intervallo agli eventi senza turno e non confermati. 0.6.3: OCR HP assoluti e percentuali, accoppiamento spaziale sperimentale HUD landscape; nessuna stima da pixel delle barre, nessuna attribuzione automatica del danno. 0.6.4: specie e bersaglio verificabili per evento, modulo SP/HP/natura/abilità/strumento con JSON avanzato mantenuto. 0.7: coach locale a regole su eventi confermati con lato e turno, controllo velocità, Wide Guard/spread, KO e scenari condizionali. Non addestrato, non valuta mosse legali alternative in automatico. I vecchi registri restano leggibili; esportarli prima di rianalizzare (sovrascrive le correzioni). Setup Android esplicito in CI per risolvere sdkmanager assente; esito da verificare.

## Dataset 0.7.1 (PC)
Catalogo iniziale tornei Champions e validatore offline in [dataset](dataset/README.md). Nessun video o esempio di training acquisito; autorizzazioni da verificare. La versione Android resta 0.7.0-alpha.

## Dataset 0.7.2 (PC)
Builder offline per registri autorizzati e segmenti annotati, con controlli ID, intervalli, HP e mapping dei lati; JSONL intermedio, nessuna etichetta ML automatica. Consultare dataset/README.md. Android resta 0.7.0-alpha.

## 0.8.0-alpha — ML pipeline
Team sheet + decision validation, tournament-disjoint empirical policy training, conditional damage comparison and Android manual model import are implemented. No real training data or model bundled. Value network, joint-turn simulator, automatic state extraction and real validation are still pending. See dataset/README.md.

## Dataset 0.8.1 — Tournament Annotator
GUI locale per video autorizzati, segmenti, eventi, team sheet e decisioni validate. Avvio: `python dataset/annotator.py --catalog dataset/sources/tournaments.json`. Vedere dataset/README.md. Android resta 0.8.0-alpha; nessun dato reale importato.

## 0.9.0-beta
Technical beta: offline video OCR via FFmpeg/Tesseract, calibrated text regions, reopen saved games, workspace audit/export, reproducible model metrics, persistent local Android model. No real tournament model, species image classifier or full simulator included. See dataset/README.md; real-data and device acceptance remain open.

## 0.9.1 — Widget direct capture
Toccare REC dal gioco: su Android 14+ il widget richiede il display predefinito tramite MediaProjectionConfig, senza aprire l'archivio. Una activity traslucida separata chiede il consenso e si chiude; il servizio in primo piano avvia la cattura dopo un breve intervallo. Android 10–13 usa il consenso standard. Il consenso è sempre necessario; il produttore può mantenere il selettore. La cattura intera include notifiche, widget e altre app: interrompere prima di visualizzare dati privati. Cattura singola app ancora disponibile dal percorso normale, se supportata. Rotazione durante la sessione, OEM e ritorno effettivo al gioco da verificare su dispositivo.

## 0.9.8-beta
OCR benchmark against complete reviewed gold, bounded per-region OCR cache, calibrated experimental HP bar and template candidates on PC; workspace-backed same-patch training, uniform and patch-only baselines; Android batch review of imported verified move decisions linked by exact report hash. No real trained model, no automatic full-state reconstruction. Recorder/widget unchanged. See dataset/README.md.

## 1.0.0-rc1 — release candidate
MP4 export, explicit reanalysis confirmation, transactional model replacement, consistent hierarchical count validation, stale batch export checks, APK checksum and device acceptance gate. No stable tag yet; see [release procedure](docs/RELEASE.md). Recorder/widget unchanged. OCR and ML remain experimental, no trained tournament model shipped.

## 1.0.0-rc2 — filtri eventi
Registro e replay: filtri combinabili per tipo, turno specifico/ignoto, stato di verifica e lato; conteggio dei risultati e reset. Replay inizialmente mostra tutta la timeline. Filtri di sola visualizzazione, non cambiano JSON o report. Turni non rilevati restano ignoti; assegnazione manuale disponibile. Feedback RC1: una partita registrata con successo, turni non riconosciuti. Collaudo RC2 ancora richiesto.

## 2.0.0-alpha1 — VGC Data Manager
First personal-match SQLite archive on PC, checksum-verified portable Android ZIP, indexed events and conditional damage scenarios, explicit provenance facts, JSONL observations and SQLite backup. See [Data Manager](data_manager/README.md). Manual transfer only; no automatic deletion or real ML training. RC2 recorder stable release remains unapproved.

## 2.0.0-alpha8
Retention receipt, report-only archive, manual one-shot LAN transfer, personal review candidates and validated predecision annotations, session-disjoint empirical training and experimental PC-only MLP, checksum-wrapped empirical model distribution. No real model trained or automatic turn reconstruction. See data_manager/README.md.
