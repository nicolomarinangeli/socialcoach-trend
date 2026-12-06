# Social Coach · Trend

Raccoglie ogni giorno i trend e li pubblica come `docs/trend.json` su GitHub Pages.
L'app Social Coach scarica quel file (gratis, senza server).

## Come funziona
- `aggiorna_trend.py` legge Google Trends Italia, Hacker News e (se c'è la chiave) YouTube,
  aggiunge i formati scelti a mano in `trend-curati.json` e scrive `docs/trend.json`.
- Se tutte le fonti online falliscono, il file precedente resta com'è.
- `.github/workflows/aggiorna.yml` lo lancia quattro volte al giorno (05:17, 11:17, 17:17, 23:17 UTC).
- `storico.json` ricorda per 14 giorni quanto valeva ogni trend: dal confronto con ieri nasce il ciclo di vita
  (nuovo oggi, in crescita, in lista da N giorni, in calo), con un consiglio diverso per ogni fase.

## Da fare una volta
1. Repo **pubblico** su GitHub, push di questa cartella.
2. Settings → Pages → Deploy from a branch → `main` / cartella `/docs`.
3. (Facoltativo) Settings → Secrets → `YOUTUBE_API_KEY`, chiave gratuita di YouTube Data API v3.
4. Nell'app, impostare l'indirizzo `https://<utente>.github.io/<repo>/trend.json` in `FonteTrend.url`.

## Formati scelti a mano
`trend-curati.json`: ogni voce ha `verificato` e `validoGiorni`; dopo la scadenza l'app la nasconde.
Riguardarli ogni due settimane.

## Prova in locale
```
python3 aggiorna_trend.py && cd docs && python3 -m http.server 8765
```
