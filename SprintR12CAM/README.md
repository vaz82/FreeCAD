# Sprint R12 CAM Workbench

Workbench CAM dedicato alla Uniteam Sprint R12 con generazione di programmi TPA per Albatros 2.2.5.

## Principi

- Il workbench resta separato dal codice core di FreeCAD.
- Il controller Albatros e la configurazione macchina non vengono modificati.
- Le operazioni CAM sono rappresentate in modo indipendente dal postprocessore.
- Il postprocessore TPA viene implementato solo sulla base di programmi EdiCAD reali e confronti controllati.
- Nessun programma generato deve essere eseguito sulla macchina senza verifica preventiva.

## Prime funzioni

1. Setup del pannello: dimensioni, origine, orientamento e sei facce.
2. Operazione Linea: faccia, punto iniziale/finale, utensile e profondità.
3. Anteprima geometrica del percorso.
4. Esportazione TPA, inizialmente limitata ai parametri verificati.

## Installazione di sviluppo

Copiare la cartella `SprintR12CAM` nella directory `Mod` della propria installazione FreeCAD, quindi riavviare FreeCAD. La cartella contiene `Init.py` e `InitGui.py` ed è progettata come workbench esterno.

## Stato

- Workbench registrato come modulo esterno.
- Comando **Crea setup pannello** disponibile in menu e toolbar.
- Il comando crea un grezzo 3D rettangolare con proprietà dimensionali e materiale.
- Modello dati dell'operazione Linea presente, ma comando grafico e anteprima percorso non ancora implementati.
- Nessun postprocessore macchina dichiarato compatibile in questa fase.

### Primo test in FreeCAD

1. Copiare `SprintR12CAM` nella directory `Mod` della propria installazione FreeCAD.
2. Avviare FreeCAD e selezionare il workbench **Sprint R12 CAM**.
3. Eseguire **Sprint R12 CAM → Crea setup pannello**.
4. Inserire dimensioni reali del pannello e verificare il grezzo nella vista 3D.

Il comando crea esclusivamente la geometria del grezzo. Non genera né invia dati alla macchina.
