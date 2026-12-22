# Termometri BLE 2.3.0 · Documentazione per Windows

[Scarica l’eseguibile Windows x64](https://github.com/danyblitz-bit/termometri-ble/releases/download/v2.3.0/Termometri-BLE-2.3.0-Windows-x64.exe) · [Release 2.3.0 e impronte SHA-256](https://github.com/danyblitz-bit/termometri-ble/releases/tag/v2.3.0)

| Per iniziare | Dove andare |
|---|---|
| Aprire l’app e collegare i termometri | [Avvio rapido](../README.md#avvio-rapido) |
| Configurare avvisi, sincronizzazione e copie di sicurezza | [Guida all’uso](../GUIDA.md) |
| Controllare compatibilità e prove su dispositivi reali | [Verifiche della versione 2.3.0](../VERIFICA_FUNZIONI.md) |
| Ricostruire il programma dai sorgenti | [Compilazione per Windows](../packaging/windows/README.md) |

## Aggiornamenti su conferma

La versione 2.3.0 controlla all’avvio le release stabili di GitHub. Puoi anche scegliere **Strumenti → Cerca aggiornamenti…**. Con **Aggiorna e riavvia**, il programma scarica l’EXE, controlla il manifesto firmato e l’impronta del file ed esegue una prova di avvio. Il registro e le preferenze restano sul PC.

## Grafici e sensori

Nella colonna di sinistra puoi controllare le letture e la carica dei tre termometri. Seleziona un sensore per vedere l’andamento di temperatura e umidità nel periodo scelto.

![Tema scuro, tre termometri e andamento nelle ultime 24 ore](termometri-ble.png)

## Avvisi

Nell’esempio il termometro del terrazzo ha rilevato 19,6 °C, superando il massimo impostato di 19 °C. Puoi rivedere la segnalazione in **Messaggi** e cambiare le soglie in **Nome e avvisi**.

![Tema chiaro, superamento del limite di temperatura e messaggio registrato](avvisi.png)

Le schermate sono state generate con Termometri BLE 2.3.0 usando esclusivamente dati dimostrativi.
