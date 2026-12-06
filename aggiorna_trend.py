#!/usr/bin/env python3
"""Raccoglie i trend da fonti gratuite e scrive docs/trend.json per l'app Social Coach.

Fonti (solo librerie standard di Python):
  - Google Trends Italia (RSS pubblico, senza chiave): argomenti di ricerca del giorno
  - Hacker News (API pubblica, senza chiave): discussioni tech del giorno
  - YouTube Data API (facoltativa: serve YOUTUBE_API_KEY): video più visti in Italia
  - trend-curati.json: formati scelti a mano (per TikTok, Instagram e quello che non ha API)

Se una fonte non risponde, si salta e le altre vanno avanti. Se TUTTE le fonti online falliscono,
non si sovrascrive il file: l'app continua a vedere l'ultimo buono.
"""
import json, os, re, sys, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

QUI = os.path.dirname(os.path.abspath(__file__))
USCITA = os.path.join(QUI, "docs", "trend.json")
STORICO = os.path.join(QUI, "storico.json")
ORA = datetime.now(timezone.utc)
OGGI = ORA.strftime("%Y-%m-%d")
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
        "settembre", "ottobre", "novembre", "dicembre"]

# Argomenti su cui un consiglio di «cavalcare il trend» sarebbe di cattivo gusto.
DELICATI = re.compile(
    r"\b(mort[eoai]|morir|mori|lutto|funeral\w*|omicid\w*|strage|attentat\w*|guerra|bombard\w*|terremot\w*|"
    r"alluvion\w*|incident\w*|suicid\w*|stupr\w*|violenz\w*|arrest\w*|uccis\w*|vittim\w*|tragedi\w*|"
    r"killed|dies|dead|death|shooting|attack|war|murder|"
    # politica: un profilo di lavoro non dovrebbe schierarsi per un argomento del giorno
    r"meloni|schlein|salvini|governo|premier|elezion\w*|parlamento|senato|cremlino|putin|trump|zelensky|atreju|"
    r"ministr\w*|partito|politic\w*|israele|gaza|hamas|ucraina|election|senate|congress)\b", re.I)


def scarica(url, intestazioni=None, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 SocialCoachTrend", **(intestazioni or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


COMUNI = {"the", "a", "an", "why", "how", "what", "who", "when", "is", "are", "do", "does", "can", "should", "i", "we", "my", "our",
          "this", "that", "new", "show", "ask", "tell", "from", "in", "on", "to", "for", "when", "after", "before", "using", "one"}
PREFISSI_HN = {"show hn": "Mostro su HN", "ask hn": "Domanda su HN", "tell hn": "Su HN"}


def nomi_propri(testo):
    """Nomi di prodotti e aziende dell'originale (Mistral, SwiftUI, GPT-5, iOS...): nella traduzione devono restare identici."""
    nomi = []
    inizio = True
    primo = True
    for parola in re.findall(r"[^\s]+", testo):
        nudo = re.sub(r"(?:'s|’s)?[\W_]*$", "", re.sub(r"^[\W_]+", "", parola))
        if nudo and (not inizio or (primo and nudo.lower() not in COMUNI and nudo[0].isupper())):
            if (nudo[0].isupper() or any(c.isdigit() for c in nudo)
                    or any(c.isupper() for c in nudo[1:])) and nudo.upper() not in ("HN", "I", "A"):
                nomi.append(nudo)
        primo = False
        inizio = parola.endswith((":", ".", "?", "!", "—", "–"))
    return nomi


def traduci(testo):
    """Inglese -> italiano con MyMemory (gratis, senza chiave). Se fallisce o storpia un nome proprio, None
    (il titolo resta in inglese: meglio un titolo corretto in inglese che un nome sbagliato in italiano)."""
    prefisso = ""
    m = re.match(r"^(show|ask|tell) hn\s*:\s*", testo, re.I)
    if m:
        prefisso = PREFISSI_HN[m.group(1).lower() + " hn"] + ": "
        testo = testo[m.end():]
    try:
        q = urllib.parse.urlencode({"q": testo[:450], "langpair": "en|it"})
        r = json.loads(scarica("https://api.mymemory.translated.net/get?" + q, timeout=15))
        t = (r.get("responseData") or {}).get("translatedText", "").strip()
        if r.get("responseStatus") == 200 and t and "MYMEMORY" not in t.upper() and t.lower() != testo.lower():
            mancanti = [n for n in nomi_propri(testo) if n not in t]
            if mancanti:
                print(f"Traduzione scartata, nomi storpiati {mancanti}: {t}")
                return None
            return prefisso + t
    except Exception:
        pass
    return None


def iso(d):
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def maiuscola(s):
    return " ".join(w[:1].upper() + w[1:] for w in s.split(" "))


# Parole che legano un argomento del giorno a una o più nicchie (nomi di CategoriaNicchia nell'app).
# Se nessuna parola corrisponde, l'argomento è «generica»: lo vede solo chi non ha una nicchia precisa.
TEMI = [
    (["sviluppoApp", "tech"], r"app|iphone|ios|android|apple|google|openai|chatgpt|claude|anthropic|\bai\b|intelligenza artificiale|"
        r"microsoft|\bmeta\b|tesla|nvidia|samsung|software|chip|programm\w*|cyber\w*|hacker|starlink|robot|smartphone|algoritm\w*"),
    (["musica", "creativo"], r"concert\w*|album|canzon\w*|cantant\w*|tour|sanremo|festival|band|brano|singolo|spettacol\w*|"
        r"film|serie tv|attor\w*|attric\w*|tv|programma|conduttric\w*|conduttor\w*|netflix|teatro|X Factor|amici|rai"),
    (["finanza", "professionista"], r"borsa|bitcoin|cripto\w*|inflazione|\bbce\b|tassi|mutuo|banca|azioni|inps|tasse|fisco|"
        r"stipendi\w*|pension\w*|bonus|spread|euro|dollaro|economia"),
    (["viaggi"], r"volo|voli|aeroporto|vacanz\w*|turismo|hotel|treni|sciopero|neve|meteo|maltempo|crociera|capodanno|ponte"),
    (["cucina"], r"ricett\w*|cibo|ristorant\w*|chef|panettone|pandoro|cucina|pizza|vino|natale a tavola"),
    (["moda", "bellezza", "negozio", "marketing"], r"black friday|cyber monday|saldi|sfilata|moda|outfit|regali di natale|shopping|offerte|sconti"),
    (["formazione"], r"scuola|universit\w*|maturit\w*|esame|concorso|studenti|docent\w*|test di ammissione"),
    (["casa"], r"casa|arredo|bollett\w*|ristrutturaz\w*|energia|affitt\w*|condomin\w*"),
]


def nicchie_per(testo):
    t = testo.lower()
    out = []
    for nicchie, rx in TEMI:
        if re.search(r"\b(?:" + rx.lower() + r")\b", t):
            out += [n for n in nicchie if n not in out]
    return out or ["generica"]


def google_trends():
    xml = scarica("https://trends.google.com/trending/rss?geo=IT")
    ns = {"ht": "https://trends.google.com/trending/rss"}
    voci = []
    for it in ET.fromstring(xml).iter("item"):
        titolo = (it.findtext("title") or "").strip()
        if not titolo or DELICATI.search(titolo):
            continue
        t = (it.findtext("ht:approx_traffic", namespaces=ns) or "0").replace("+", "").replace(".", "").replace(",", "")
        traffico = int(t) if t.isdigit() else 0
        fonte = (it.findtext("ht:news_item/ht:news_item_source", namespaces=ns) or "").strip()
        notizie = " ".join((n.findtext("ht:news_item_title", namespaces=ns) or "") for n in it.findall("ht:news_item", ns))
        data = ORA
        try:
            data = parsedate_to_datetime(it.findtext("pubDate"))
        except Exception:
            pass
        voci.append((traffico, titolo, fonte, data, nicchie_per(titolo)))
    voci.sort(reverse=True)
    out = []
    # Fino a 6 argomenti con una nicchia riconosciuta e 2 generici, i più cercati di ciascun gruppo.
    scelti = [v for v in voci if v[4] != ["generica"]][:6] + [v for v in voci if v[4] == ["generica"]][:2]
    for traffico, titolo, fonte, data, nicchie in scelti:
        for p in ("x", "threads", "tiktok", "instagram"):
            spia = p in ("tiktok", "instagram")
            out.append({
                "titolo": maiuscola(titolo),
                "piattaforma": p,
                "stato": "alPicco" if traffico >= 5000 else "inSalita",
                "aggiornato": iso(data),
                "descrizione": f"Tra le ricerche più cercate in Italia oggi (oltre {traffico} ricerche)."
                               + (" Non è un dato di questa piattaforma: è un segnale di cosa interessa alle persone adesso." if spia else "")
                               + (f" Se ne parla su {fonte}." if fonte else ""),
                "consiglio": "Pubblica solo se riesci a collegarlo davvero al tuo lavoro: un argomento caldo fuori tema "
                             "attira le persone sbagliate. Aggiungi un esempio tuo per renderlo credibile.",
                "formula": "argomentoCaldo",
                "fonte": "Google Trends Italia · oggi" + (" (spia per i social)" if spia else ""),
                "validoOre": 36,
                "_chiave": "g:" + titolo.lower(), "_punti": max(traffico, 1),
                # Le ricerche generiche (tv, cronaca, sport) non c'entrano con un mestiere: le vede chi non ha
                # una nicchia precisa. Quelle di tecnologia vanno a chi fa app e tech.
                "nicchie": nicchie,
            })
    return out


# Hacker News: una storia entra solo se parla di qualcosa che tocca davvero chi sviluppa app o lavora nella tecnologia.
# Ogni tema porta la frase che spiega PERCHÉ interessa a chi sviluppa: l'app la usa nei post, senza segnaposto.
HN_TEMI = [
    (r"\bai\b|llms?|gpt|chatgpt|openai|claude|anthropic|gemini|copilot|language models?|machine learning|agents?",
     "l'intelligenza artificiale cambia cosa si può costruire da soli e quanto in fretta"),
    (r"apple|ios|iphone|ipad|xcode|swift\w*|app store|android|kotlin|google play|mobile|testflight|\bapps?\b",
     "cambia gli strumenti o le regole delle piattaforme su cui si pubblicano le app"),
    (r"privacy|security|vulnerabilit\w*|breach|encrypt\w*|cryptograph\w*|passkeys?|tracking|gdpr",
     "tocca i dati degli utenti delle app e cosa si può chiedere o conservare"),
    (r"api|sdk|open.?source|github|rust|python|javascript|typescript|database|sqlite|framework|compiler|programming|"
     r"developers?|coding|software|\bgit\b",
     "è uno strumento o una pratica del lavoro di tutti i giorni di chi sviluppa, e si può provare subito in un'app"),
    (r"startups?|indie|saas|pricing|subscriptions?|solo founder|side project|revenue",
     "tocca come si lancia e si guadagna con un prodotto digitale, anche da soli"),
    (r"\bui\b|\bux\b|accessib\w*|design system",
     "tocca come le persone usano le interfacce delle app"),
]


def taglia_titolo(t, n=150):
    if len(t) <= n:
        return t
    return t[:n].rsplit(" ", 1)[0].rstrip(" ,;:-") + "…"


def legame_hn(titolo):
    t = titolo.lower()
    for rx, frase in HN_TEMI:
        if re.search(r"\b(?:" + rx + r")\b", t):
            return frase
    return None


def hacker_news():
    ids = json.loads(scarica("https://hacker-news.firebaseio.com/v0/topstories.json"))[:40]
    storie = []
    for i in ids:
        try:
            s = json.loads(scarica(f"https://hacker-news.firebaseio.com/v0/item/{i}.json", timeout=10))
        except Exception:
            continue
        if not s or s.get("type") != "story" or s.get("score", 0) < 120 or DELICATI.search(s.get("title", "")):
            continue
        legame = legame_hn(s.get("title", ""))
        if legame:  # senza un legame vero con chi sviluppa, la storia non si mostra
            s["_legame"] = legame
            storie.append(s)
    storie.sort(key=lambda s: s["score"], reverse=True)
    out = []
    for s in storie[:3]:
        data = datetime.fromtimestamp(s.get("time", ORA.timestamp()), timezone.utc)
        it = traduci(s["title"][:200])
        legame = s["_legame"]
        for p in ("x", "threads"):
            out.append({
                "titolo": taglia_titolo(it or s["title"]),
                **({} if it else {"lingua": "en"}),
                "piattaforma": p,
                "stato": "alPicco" if s["score"] >= 500 else "inSalita",
                "aggiornato": iso(data),
                "descrizione": f"Una delle discussioni più votate oggi su Hacker News ({s['score']} punti), il sito dove si ritrovano "
                               f"gli sviluppatori. Perché c'entra con chi sviluppa app: {legame}."
                               + (f" Titolo originale: «{s['title'][:120]}» (tradotto in automatico)." if it else " Il titolo è in inglese."),
                "consiglio": "Non ripetere la notizia: racconta cosa cambia per te che sviluppi, con un esempio tuo (un'app, una scelta, "
                             "un problema che hai avuto).",
                "legame": legame,
                "formula": "argomentoCaldo",
                "fonte": "Hacker News · oggi",
                "nicchie": ["sviluppoApp", "tech"],
                "validoOre": 36,
                "_chiave": f"hn:{s['id']}", "_punti": max(s["score"], 1),
            })
    return out


def youtube():
    chiave = os.environ.get("YOUTUBE_API_KEY")
    if not chiave:
        print("YouTube: chiave assente, salto.")
        return []
    q = urllib.parse.urlencode({"part": "snippet,statistics", "chart": "mostPopular", "regionCode": "IT",
                                "maxResults": 8, "key": chiave})
    voci = json.loads(scarica("https://www.googleapis.com/youtube/v3/videos?" + q)).get("items", [])
    buoni = [v for v in voci if not DELICATI.search(v["snippet"]["title"])][:3]
    if not buoni:
        return []
    elenco = "; ".join(f"«{v['snippet']['title'][:60]}» ({int(v.get('statistics', {}).get('viewCount', 0)):,} visualizzazioni)"
                       .replace(",", ".") for v in buoni)
    return [{
        "titolo": "Come aprono i video più visti oggi su YouTube",
        "piattaforma": "youtube",
        "stato": "alPicco",
        "aggiornato": iso(ORA),
        "descrizione": "Tra i più visti in Italia adesso: " + elenco + ".",
        "consiglio": "Guarda i primi 10 secondi di questi video: com'è fatto il gancio? Copia la struttura, non il contenuto.",
        "formula": "consiglio",
        "fonte": "YouTube Italia · oggi",
        "validoOre": 36,
    }]


def curati():
    with open(os.path.join(QUI, "trend-curati.json"), encoding="utf-8") as f:
        voci = json.load(f)
    out = []
    for v in voci:
        d = datetime.fromisoformat(v.pop("verificato")).replace(tzinfo=timezone.utc)
        v["aggiornato"] = iso(d)
        v["fonte"] = f"Scelto a mano il {d.day} {MESI[d.month - 1]}"
        v.setdefault("validoOre", 24 * v.pop("validoGiorni", 14))
        out.append(v)
    return out


# ---- Ciclo di vita: ogni giorno si fotografa quanto vale un trend e lo si confronta con i giorni prima ----

CONSIGLI_FASE = {
    "nuovo": "Compare nella lista oggi per la prima volta: se vuoi usarlo, meglio oggi che fra qualche giorno.",
    "sale": "Sta crescendo rispetto a ieri: è un buon momento per pubblicare.",
    "picco": "È in lista da giorni, quindi probabilmente lo hanno già fatto in molti: pubblica solo con un angolo tuo.",
    "cala": "Sta calando: salta, a meno che il post sia già pronto.",
}


def carica_storico():
    try:
        with open(STORICO, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def fase(storico, chiave, punti):
    """(codice, stato, etichetta) in base a come è cambiato rispetto all'ultimo giorno registrato."""
    giorni = storico.setdefault(chiave, {})
    giorni[OGGI] = punti
    prima = sorted(d for d in giorni if d < OGGI)
    if prima:
        distanza = (datetime.strptime(OGGI, "%Y-%m-%d") - datetime.strptime(prima[-1], "%Y-%m-%d")).days
        if distanza > 3:           # sparito per un po': conta come nuovo
            prima = []
    if not prima:
        return "nuovo", "inSalita", "Nuovo oggi"
    n = len(prima) + 1
    rapporto = punti / max(giorni[prima[-1]], 1)
    if rapporto >= 1.3:
        return "sale", "inSalita", "In crescita rispetto a ieri"
    if rapporto <= 0.75:
        return "cala", "inCalo", "In calo rispetto a ieri"
    return "picco", "alPicco", f"In lista da {n} giorni"


def applica_ciclo(trend):
    storico = carica_storico()
    visti = {}
    for t in trend:
        chiave, punti = t.pop("_chiave", None), t.pop("_punti", None)
        if not chiave:
            continue
        if chiave not in visti:
            visti[chiave] = fase(storico, chiave, punti)
        codice, stato, etichetta = visti[chiave]
        t["stato"], t["ciclo"] = stato, etichetta
        t["consiglio"] = CONSIGLI_FASE[codice] + " " + t["consiglio"]
    # tengo 14 giorni e dimentico chi non si vede da due settimane
    limite = (ORA.replace(hour=0, minute=0, second=0, microsecond=0)).timestamp() - 14 * 86400
    for chiave in list(storico):
        storico[chiave] = {d: v for d, v in storico[chiave].items()
                           if datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() >= limite}
        if not storico[chiave]:
            del storico[chiave]
    with open(STORICO, "w", encoding="utf-8") as f:
        json.dump(storico, f, ensure_ascii=False, sort_keys=True, indent=0)
        f.write("\n")


def main():
    online, ok = [], 0
    for nome, f in (("Google Trends", google_trends), ("Hacker News", hacker_news), ("YouTube", youtube)):
        try:
            r = f()
            print(f"{nome}: {len(r)} trend")
            online += r
            ok += 1 if r else 0
        except Exception as e:
            print(f"{nome}: errore, salto ({e})", file=sys.stderr)
    if ok == 0:
        print("Nessuna fonte online ha risposto: lascio il file com'è.", file=sys.stderr)
        sys.exit(0)
    applica_ciclo(online)
    tutti = online + curati()
    with open(USCITA, "w", encoding="utf-8") as f:
        json.dump({"generato": iso(ORA), "trend": tutti}, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"Scritti {len(tutti)} trend in {USCITA}")


if __name__ == "__main__":
    main()
