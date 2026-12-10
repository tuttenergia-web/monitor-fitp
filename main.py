print(">>> STO ESEGUENDO monitor_tornei_fitp_ibrido.py <<<")

import os
print("FILE IN ESECUZIONE:", os.path.abspath(__file__))
import time
import json
import requests
from datetime import datetime, timedelta

# ---------------------------------------------------------
# CONFIGURAZIONE
# ---------------------------------------------------------

API_URL = "https://dp-myfit-test-function-v2.azurewebsites.net/api/v2/tornei/puc/list"

CHAT_ID = "6701954823"
BOT_TOKEN = "8526952303:AAEhm6qBxy48ClZNKrLWbU28-qzHOyBCTB0"

PROVINCIA = "MI"
INTERVALLO = 30  # secondi tra un ciclo e l'altro

MEMORIA_FILE = "tornei_memoria.json"          # memoria cumulativa (chiavi già viste)
STATO_FILE = "tornei_stato_precedente.json"   # fotografia filtrata precedente

# ---------------------------------------------------------
# TRACKING ERRORI (per notifica condizionata)
# ---------------------------------------------------------

errori_recenti = []  # lista di datetime degli errori avvenuti


# ---------------------------------------------------------
# MEMORIA CUMULATIVA
# ---------------------------------------------------------

def carica_memoria():
    if not os.path.exists(MEMORIA_FILE):
        return set()
    try:
        with open(MEMORIA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return set(data)
    except Exception as e:
        print("Errore lettura memoria:", e)
        return set()


def salva_memoria(memoria_set):
    try:
        with open(MEMORIA_FILE, "w", encoding="utf-8") as f:
            json.dump(list(memoria_set), f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("Errore salvataggio memoria:", e)


# ---------------------------------------------------------
# STATO PRECEDENTE
# ---------------------------------------------------------

def carica_stato_precedente():
    if not os.path.exists(STATO_FILE):
        return set()
    try:
        with open(STATO_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return set(data)
    except Exception as e:
        print("Errore lettura stato precedente:", e)
        return set()


def salva_stato_precedente(stato_set):
    try:
        with open(STATO_FILE, "w", encoding="utf-8") as f:
            json.dump(list(stato_set), f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("Errore salvataggio stato precedente:", e)


# ---------------------------------------------------------
# TELEGRAM
# ---------------------------------------------------------

def invia_telegram(msg):
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        payload = {
            "chat_id": CHAT_ID,
            "text": msg,
            "parse_mode": "Markdown"
        }
        r = requests.post(url, json=payload, timeout=20)
        print(f"Telegram status: {r.status_code}")
        return r.status_code == 200
    except Exception as e:
        print(f"Errore Telegram: {e}")
        return False


# ---------------------------------------------------------
# CHIAMATA API (UNICA, fetchrows=500, finestra dinamica)
# ---------------------------------------------------------

def scarica_tornei():

    oggi = datetime.now()
    data_inizio_dinamica = (oggi + timedelta(days=7)).strftime("%d/%m/%Y")

    anno_corrente = oggi.year
    data_fine_dinamica = f"31/12/{anno_corrente}"

    print(f"Finestra dinamica: da {data_inizio_dinamica} a {data_fine_dinamica}")

    payload = {
        "guid": "",
        "profilazione": "",
        "freetext": None,
        "id_regione": None,
        "id_provincia": None,
        "id_stato": None,
        "ambito": None,
        "categoria_eta": None,
        "classifica": None,
        "data_fine": data_fine_dinamica,
        "data_inizio": data_inizio_dinamica,
        "fetchrows": 500,
        "id_area_regionale": None,
        "id_classifica": None,
        "id_disciplina": 4332,
        "massimale_montepremi": None,
        "rowstoskip": 0,
        "sesso": None,
        "sortcolumn": "data_inizio",
        "sortorder": "asc",
        "tipo_competizione": None
    }

    print("Chiamata API unica (fetchrows=500)...")
    r = requests.post(API_URL, json=payload, timeout=20)
    print("BODY:", r.text)
    r.raise_for_status()
    data = r.json()
    competizioni = data.get("competizioni", [])
    print(f"Tornei totali ricevuti: {len(competizioni)}")

    return competizioni


# ---------------------------------------------------------
# FILTRI
# ---------------------------------------------------------

def filtra_tornei(tornei):
    validi = []

    for t in tornei:
        nome_torneo = (t.get("nome_torneo") or "").strip().upper()
        provincia = (t.get("sigla_provincia") or "").strip().upper()

        # --- NUOVA LOGICA DI SELEZIONE ---
        if not (
            nome_torneo.startswith("LOMB")
            or nome_torneo.startswith("CIRCUITO REGIONALE LOMBARDO")
        ):
            continue

        if provincia != PROVINCIA:
            continue

        validi.append(t)

    print(">>> NUMERO TORNEI VALIDATI:", len(validi))
    return validi


# ---------------------------------------------------------
# CHIAVE STABILE
# ---------------------------------------------------------

def chiave_torneo(t):
    nome = (t.get("nome_torneo") or "").strip()
    citta = (t.get("citta") or "").strip()
    prov = (t.get("sigla_provincia") or "").strip().upper()
    return f"{nome}|{citta}|{prov}"


def format_linea(t):
    nome = (t.get("nome_torneo") or "").strip()
    citta = (t.get("citta") or "").strip()
    prov = (t.get("sigla_provincia") or "").strip().upper()

    data_inizio = (t.get("data_inizio") or "").strip()
    data_fine = (t.get("data_fine") or "").strip()

    # Se mancano le date, evita di mostrare " → "
    if data_inizio and data_fine:
        date_str = f"{data_inizio} → {data_fine}"
    else:
        date_str = ""

    # Usa date_str nella riga finale
    if date_str:
        return f"- {nome} ({citta} - {prov}) — {date_str}"
    else:
        return f"- {nome} ({citta} - {prov})"


# ---------------------------------------------------------
# LOOP PRINCIPALE
# ---------------------------------------------------------

def main():
    print("Avvio monitor tornei FITP (versione ibrida, memoria cumulativa)...")

    memoria = set()
    print(f"Memoria iniziale (tornei mai visti): {len(memoria)}")

    stato_precedente = carica_stato_precedente()
    print(f"Stato precedente (fotografia filtrata): {len(stato_precedente)}")

    global errori_recenti

    while True:
        try:
            print("\nScarico tornei...")
            tornei = scarica_tornei()

            validi = filtra_tornei(tornei)

            print("Tornei validati in questo ciclo:")
            for t in validi:
                print(" -", format_linea(t))

            foto_corrente = set()
            mappa_corrente = {}
            for t in validi:
                k = chiave_torneo(t)
                foto_corrente.add(k)
                mappa_corrente[k] = t

            print(f"Fotografia corrente (chiavi uniche): {len(foto_corrente)}")

            nuovi_in_memoria = foto_corrente - memoria

            if nuovi_in_memoria:
                print(f"📌 Trovati {len(nuovi_in_memoria)} tornei nuovi rispetto alla memoria cumulativa.")

                memoria |= nuovi_in_memoria
                salva_memoria(memoria)

                msg_lines = []
                msg_lines.append("🎾 *Nuovi tornei Milano (finestra dinamica):*")
                msg_lines.append("")

                for k in sorted(nuovi_in_memoria):
                    t = mappa_corrente.get(k)
                    if t is None:
                        nome, citta, prov = k.split("|")
                        t = {
                            "nome_torneo": nome,
                            "citta": citta,
                            "sigla_provincia": prov
                        }
                    msg_lines.append(format_linea(t))

                msg = "\n".join(msg_lines)
                invia_telegram(msg)

            else:
                print("Nessun torneo nuovo rispetto alla memoria cumulativa. Nessuna notifica inviata.")

            stato_precedente = foto_corrente
            salva_stato_precedente(stato_precedente)

            print("\n" + "="*60)
            print(f" CICLO COMPLETATO — Tornei ricevuti: {len(tornei)} — Validati: {len(validi)} ")
            print("="*60 + "\n")

        except Exception as e:
            print(f"Errore generale: {e}")

            # --- LOGICA "2 ERRORI NELLO STESSO MINUTO" ---
            ora = datetime.now()
            errori_recenti.append(ora)

            # Mantieni solo errori negli ultimi 60 secondi
            errori_recenti = [t for t in errori_recenti if ora - t <= timedelta(seconds=60)]

            if len(errori_recenti) >= 2:
                invia_telegram(f"⚠️ Errore nel monitor FITP (2 errori nello stesso minuto):\n{e}")
            else:
                print("Errore silenziato (solo 1 errore nel minuto).")

        print(f"Attendo {INTERVALLO} secondi...")
        time.sleep(INTERVALLO)


if __name__ == "__main__":
    main()