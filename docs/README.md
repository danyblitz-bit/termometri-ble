# Termometri BLE 2.4.1 · Documentazione per Windows

[Scarica l’eseguibile Windows x64](https://github.com/danyblitz-bit/termometri-ble/releases/download/v2.4.1/Termometri-BLE-2.4.1-Windows-x64.exe) · [Release 2.4.1 e impronte SHA-256](https://github.com/danyblitz-bit/termometri-ble/releases/tag/v2.4.1)

| Per iniziare | Dove andare |
|---|---|
| Aprire l’app e collegare i termometri | [Avvio rapido](../README.md#avvio-rapido) |
| Configurare avvisi, sincronizzazione e copie di sicurezza | [Guida all’uso](../GUIDA.md) |
| Controllare compatibilità e prove su dispositivi reali | [Verifiche della versione 2.4.1](../VERIFICA_FUNZIONI.md) |
| Ricostruire il programma dai sorgenti | [Compilazione per Windows](../packaging/windows/README.md) |

## Ricerca Bluetooth

Al primo avvio l’app cerca automaticamente i termometri vicini. Se ne usi già uno, scegli **+ Aggiungi**. Puoi selezionare più schede in una volta sola. Nell’esempio il primo e il terzo termometro sono selezionati. Premi **Aggiungi (2)** per registrarli e richiedere il loro storico. Il secondo resta soltanto tra i risultati di ricerca.

![Ricerca Bluetooth con tre termometri vicini e due selezionati](ricerca.png)

## Ripristino di un termometro

Apri **+ Aggiungi** e attendi il segnale. Un termometro rimosso si riconosce dal nome salvato e dalla scritta **Rimosso · Storico conservato**. Nell’esempio, premi **Ripristina** accanto a **Terrazzo** per riattivare lo stesso registro, con il nome, le impostazioni e le misure già presenti. L’app richiederà al termometro i campioni mancanti ancora disponibili.

![Termometro Terrazzo rilevato con il suo nome e il pulsante Ripristina](ripristino.png)

## Aggiornamenti su conferma

La versione 2.4.1 controlla all’avvio le release stabili di GitHub. Puoi anche scegliere **Strumenti → Cerca aggiornamenti…**. Con **Aggiorna e riavvia**, il programma scarica l’EXE, controlla il manifesto firmato e l’impronta del file ed esegue una prova di avvio. Il registro e le preferenze restano sul PC.

## Ripresa dopo lo standby

Un annuncio ricevuto prima della sospensione può arrivare all’app quando il PC si riattiva. L’app lo colloca nel grafico all’ora di ricezione fornita da Windows. Le letture in ritardo restano disponibili nello storico e nel CSV.

## Recupero al ritorno del segnale

Se manca almeno un minuto intero di letture di un termometro già sincronizzato, il primo annuncio Bluetooth al rientro avvia il recupero dello storico. Se c’è un’altra operazione in corso, il termometro viene messo in coda. Non occorre attendere l’avviso dei tre minuti o selezionare il sensore.

## Grafici e sensori

Nella colonna di sinistra puoi controllare le letture e la carica dei tre termometri. Seleziona un sensore per vedere l’andamento di temperatura e umidità nel periodo scelto.

![Tema scuro, tre termometri e andamento nelle ultime 24 ore](termometri-ble.png)

## Avvisi

Nell’esempio il termometro del terrazzo ha rilevato 19,6 °C, superando il massimo impostato di 19 °C. Puoi rivedere la segnalazione in **Messaggi** e cambiare le soglie in **Nome e avvisi**.

![Tema chiaro, superamento del limite di temperatura e messaggio registrato](avvisi.png)

## Contatti di Odd Studios

Fai clic su **Odd Studios** sotto i sensori per aprire la finestra dei contatti. Fai clic sul logo per ingrandirla. Puoi scrivere a [8odd.studios8@gmail.com](mailto:8odd.studios8@gmail.com) o copiare l’indirizzo.

![Finestra dei contatti con logo Odd Studios, versione e indirizzo email](contatti.png)

Le schermate sono state generate con Termometri BLE 2.4.1 usando esclusivamente dati dimostrativi.
