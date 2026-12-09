"""
update_veille.py
----------------
Met à jour la veille mensuelle du portfolio (data/veille.json).

Le script prépare la carte du MOIS PRÉCÉDENT (lancé le 1er décembre, il traite
novembre). Il fait des recherches web sur les sources de confiance, contrôle le
résultat, vérifie les liens puis fusionne le mois dans data/veille.json
(un mois déjà présent est remplacé). Le workflow GitHub publie ensuite le fichier.

Variables d'environnement :
  ANTHROPIC_API_KEY  – clé API Anthropic (obligatoire)
  VEILLE_MOIS        – mois à traiter au format AAAA-MM (facultatif,
                       par défaut le mois précédent)

Dépendance : pip install anthropic

Sortie : code 0 si le fichier a été mis à jour, code 1 si le résultat est
invalide (le fichier n'est alors pas modifié et rien n'est publié).
"""

import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import anthropic


# ── Constantes ────────────────────────────────────────────────────────────────

MODEL = "claude-opus-5-5"
MAX_TOKENS = 32000
MAX_SEARCHES = 8          # recherches web maximum par exécution
MAX_CONTINUATIONS = 4     # reprises si l'API met le tour en pause (pause_turn)

DATA_FILE = Path(__file__).resolve().parent / "data" / "veille.json"

# Domaines de confiance : les seules sources autorisées pour la veille
ALLOWED_DOMAINS = [
    "anssi.gouv.fr",
    "cyber.gouv.fr",
    "cnil.fr",
    "legifrance.gouv.fr",
    "europa.eu",
    "numerique.gouv.fr",
    "silicon.fr",
    "lemondeinformatique.fr",
    "usine-digitale.fr",
    "next.ink",
    "nextinpact.com",
]

THEMES = ["RGPD", "Cloud", "IA", "Cyber", "Réglementation", "Identité", "Infra"]

MOIS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"]


# ── Mois à traiter ────────────────────────────────────────────────────────────

def mois_cible() -> str:
    """Renvoie le mois à traiter (AAAA-MM) : VEILLE_MOIS ou le mois précédent."""
    force = os.environ.get("VEILLE_MOIS", "").strip()
    if force:
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", force):
            raise SystemExit(f"[ERREUR] VEILLE_MOIS invalide : {force!r} (attendu AAAA-MM)")
        return force
    premier = datetime.date.today().replace(day=1)
    return (premier - datetime.timedelta(days=1)).strftime("%Y-%m")


def libelle(mois: str) -> str:
    annee, m = mois.split("-")
    return f"{MOIS_FR[int(m) - 1]} {annee}"


# ── Prompt ────────────────────────────────────────────────────────────────────

def build_prompt(mois: str, exemple: dict | None) -> str:
    exemple_txt = json.dumps(exemple, ensure_ascii=False, indent=2) if exemple else "(aucun)"
    return f"""Tu prépares la veille technologique mensuelle du portfolio d'un étudiant
en BTS SIO option SISR. Thème : la souveraineté numérique (réglementation,
cloud souverain, cybersécurité, IA, identité numérique, politiques françaises
et européennes, dépendances technologiques).

Mois à couvrir : {libelle(mois)} ({mois}).

1. Fais des recherches web pour trouver les actualités RÉELLES qui se sont
   produites pendant ce mois (publication ou événement daté du {mois}).
   Seules les sources de confiance sont accessibles : appuie-toi sur elles.
2. Retiens les 3 à 5 actualités les plus importantes et variées du mois.
   Une actualité d'un autre mois est hors sujet, même si elle est intéressante.
3. Réponds UNIQUEMENT avec un objet JSON (sans texte avant ni après), de la forme :

{{
  "mois": "{mois}",
  "resume": "2 phrases qui donnent le fil rouge du mois",
  "themes": ["1 à 3 thèmes parmi : {', '.join(THEMES)}"],
  "actus": [
    {{
      "titre": "titre court et factuel (en français)",
      "date": "AAAA-MM-JJ (ou AAAA-MM si le jour est inconnu)",
      "source": "nom du média ou de l'institution",
      "lien": "URL directe de l'article (pas une page d'accueil ni une liste)",
      "resume": "2 à 3 phrases avec les faits et chiffres clés de l'article"
    }}
  ]
}}

Règles :
- Uniquement des faits trouvés dans tes recherches, rien d'inventé.
- Chaque lien doit être l'URL exacte d'un article que tu as trouvé.
- Les actus sont triées de la plus récente à la plus ancienne.
- Français soutenu mais accessible, sans jargon inutile.

Exemple d'un mois déjà publié (même style attendu) :
{exemple_txt}
"""


# ── Appel API ─────────────────────────────────────────────────────────────────

def generer(client: anthropic.Anthropic, mois: str, exemple: dict | None) -> str:
    """Lance les recherches et renvoie le texte final (le JSON attendu)."""
    messages = [{"role": "user", "content": build_prompt(mois, exemple)}]
    tools = [{
        "type": "web_search_20260209",
        "name": "web_search",
        "max_uses": MAX_SEARCHES,
        "allowed_domains": ALLOWED_DOMAINS,
    }]

    for _ in range(MAX_CONTINUATIONS + 1):
        with client.beta.messages.stream(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            output_config={"effort": "high"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            tools=tools,
            messages=messages,
        ) as stream:
            message = stream.get_final_message()

        for block in message.content:
            if block.type == "server_tool_use" and block.name == "web_search":
                print(f"[RECHERCHE] {block.input.get('query', '?')}")

        if message.stop_reason == "pause_turn":
            # Le serveur a mis le tour en pause : on renvoie la réponse telle quelle pour continuer
            messages = messages[:1] + [{"role": "assistant", "content": message.content}]
            continue
        if message.stop_reason == "refusal":
            raise SystemExit("[ERREUR] Requête refusée par le modèle.")
        if message.stop_reason == "max_tokens":
            raise SystemExit("[ERREUR] Réponse tronquée (max_tokens atteint).")

        texte = "".join(b.text for b in message.content if b.type == "text").strip()
        usage = message.usage
        print(f"[INFO] Tokens : {usage.input_tokens} en entrée, {usage.output_tokens} en sortie")
        return texte

    raise SystemExit("[ERREUR] Trop de reprises (pause_turn).")


# ── Contrôles ─────────────────────────────────────────────────────────────────

def extraire_json(texte: str) -> dict:
    """Récupère l'objet JSON de la réponse (tolère un bloc ```json)."""
    debut, fin = texte.find("{"), texte.rfind("}")
    if debut == -1 or fin <= debut:
        raise ValueError("aucun objet JSON dans la réponse")
    return json.loads(texte[debut:fin + 1])


def domaine_autorise(url: str) -> bool:
    hote = (urllib.parse.urlparse(url).hostname or "").lower()
    return any(hote == d or hote.endswith("." + d) for d in ALLOWED_DOMAINS)


def lien_valide(url: str) -> bool:
    """Vrai si le lien répond. 401/403/429 = site qui bloque les robots : accepté."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (veille-portfolio)"})
    try:
        with urllib.request.urlopen(req, timeout=20) as rep:
            return rep.status < 400
    except urllib.error.HTTPError as e:
        return e.code in (401, 403, 429)
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def nettoyer(entree: dict, mois: str) -> dict:
    """Valide l'entrée du mois et retire les actus non conformes."""
    if entree.get("mois") != mois:
        raise ValueError(f"mois inattendu : {entree.get('mois')!r}")
    resume = str(entree.get("resume", "")).strip()
    if not resume:
        raise ValueError("résumé du mois vide")

    themes = [t for t in entree.get("themes", []) if t in THEMES][:3]

    actus = []
    for a in entree.get("actus", []):
        champs = {k: str(a.get(k, "")).strip() for k in ("titre", "date", "source", "lien", "resume")}
        raison = None
        if not all(champs.values()):
            raison = "champ manquant"
        elif not re.fullmatch(rf"{mois}(-\d{{2}})?", champs["date"]):
            raison = f"date hors du mois ({champs['date']})"
        elif not champs["lien"].startswith("https://") or not domaine_autorise(champs["lien"]):
            raison = f"lien hors des sources de confiance ({champs['lien']})"
        elif not lien_valide(champs["lien"]):
            raison = f"lien injoignable ({champs['lien']})"
        if raison:
            print(f"[ÉCARTÉ] {champs['titre'] or '?'} : {raison}")
            continue
        actus.append(champs)

    if len(actus) < 2:
        raise ValueError(f"seulement {len(actus)} actualité(s) valide(s), il en faut au moins 2")

    actus.sort(key=lambda a: a["date"], reverse=True)
    return {"mois": mois, "resume": resume, "themes": themes or ["Réglementation"], "actus": actus[:5]}


# ── Fusion dans data/veille.json ──────────────────────────────────────────────

def fusionner(entree: dict) -> None:
    donnees = json.loads(DATA_FILE.read_text(encoding="utf-8")) if DATA_FILE.exists() else []
    donnees = [m for m in donnees if m.get("mois") != entree["mois"]]
    donnees.append(entree)
    donnees.sort(key=lambda m: m["mois"], reverse=True)
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(json.dumps(donnees, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ── Point d'entrée ────────────────────────────────────────────────────────────

def main() -> None:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("[ERREUR] Variable ANTHROPIC_API_KEY manquante.")

    mois = mois_cible()
    print(f"[INFO] Veille de {libelle(mois)} | modèle {MODEL} | {MAX_SEARCHES} recherches max")

    existant = json.loads(DATA_FILE.read_text(encoding="utf-8")) if DATA_FILE.exists() else []
    exemple = next((m for m in existant if m.get("mois") != mois), None)

    client = anthropic.Anthropic()
    texte = generer(client, mois, exemple)

    try:
        entree = nettoyer(extraire_json(texte), mois)
    except (ValueError, json.JSONDecodeError) as e:
        print(f"[ERREUR] Résultat invalide : {e}")
        print("----- Réponse brute -----")
        print(texte)
        sys.exit(1)

    fusionner(entree)
    print(f"[OK] {libelle(mois)} : {len(entree['actus'])} actualité(s) écrites dans {DATA_FILE.name}")
    for a in entree["actus"]:
        print(f"     - {a['date']} · {a['source']} · {a['titre']}")


if __name__ == "__main__":
    main()
