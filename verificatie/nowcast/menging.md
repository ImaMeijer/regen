# De menging van beslisbomen en netwerk, vastgezet op 24 december 2026

Vastgezet om 08:41, voordat de menging ooit op een dag vanaf 12 december 2026 rekende. Daarna is ze live
gaan draaien op de laptop (`backend/tools/nowcast_live.py serve`). Alles komt uit de trainingsjaren 2020 tot 2023.

Op 24 december besloot Ima dat de menging als tweede model meedoet in de toets van april 2027. De afspraak staat in
`lat2.md`, onder "Aanvulling van 24 december 2026".

- Beslisbomen: `model_r4_finale`, het model van `lat2.md`.
- Netwerk: het gemiddelde, in logit, van de drie netwerken met 35 % van de rijen. Elk leerde op twee van de drie jaren.
- Kans van de menging, in logit: gewicht maal netwerk plus (1 min gewicht) maal beslisbomen. Gewicht van het netwerk:
  0,4 bij 0,1 mm per uur en 0,5 bij 1 mm per uur.
- Gewicht en drempels komen uit de voorspellingen op het jaar dat het model niet zag. Daar was elk netwerk alleen; live
  is het het gemiddelde van drie.
- De gewone waarde in de staafjes: 0,24 mm per uur voor licht, 1,92 voor vanaf 1 mm per uur.

CSI na 60 tot 120 minuten op de trainingsjaren: bomen 0,5272 en 0,3522, menging 0,5315 en 0,3606 (0,1 en 1 mm per uur).

Drempel per minuten vooruit:

| mm per uur | 15 | 30 | 45 | 60 | 75 | 90 | 105 | 120 |
|---|---|---|---|---|---|---|---|---|
| 0,1 | 0,4235 | 0,3979 | 0,3862 | 0,3756 | 0,3613 | 0,3494 | 0,3475 | 0,3422 |
| 1,0 | 0,4113 | 0,3891 | 0,3642 | 0,3304 | 0,3119 | 0,2994 | 0,2906 | 0,2803 |

Controlegetallen (sha256). `menging.json`: 38c0d96729eaf680a29e4bc2cf17eab46bfacbadfbecb6c7bf616d9e0dcad35d

| Bestand | sha256 |
|---|---|
| model_r4_finale.json | d0746477f8545e245040d18738cda2d1838f92bc0bda87ca78dca4adb0dc49a1 |
| model_r4_finale_0.1.txt | 893da2d85930f9c0ee03d04c25d9e43591aa324796b9fecada1e14862924c2f5 |
| model_r4_finale_1.0.txt | 7f36808fe25b33d71048b6433284c74a282ae1eb65b0afbec3357c702a22661b |
| netwerk_zonder_J1.pt | a9aeb596c2590c40fc581a8a0e3476e58b2fade3a1bdf20b334eb73b6524fa0c |
| schaal_J1.npz | 9656d8e007f65f8a9b7069281e6e6ad1c9a3eaafaf5dfc3fda39bd9091a454ea |
| netwerk_zonder_J2.pt | 7dce00bf8777f732fbc2f19b5d6c6f500e1a7d5f3b5f39258b45449693e663b2 |
| schaal_J2.npz | f6ea8ec78c881749b9cc0b624e0f1837c843048e5050ce091b2bcab217604817 |
| netwerk_zonder_J3.pt | df7d95d78c654486ed4d7131183a354444843df239fdfbba934c088b1b20c6b0 |
| schaal_J3.npz | 26fa4425d5ae8561d4e5bede72a5ff5405cdb4a500f26aa0e4f4d55c42c11089 |
| opzet.json | ddf43ba18558e98dc6c3fe45e8d4e51e41e4fece8b8b975b004123674bbd14c4 |
