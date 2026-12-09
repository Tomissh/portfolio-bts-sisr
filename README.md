# Portfolio BTS SIO SISR — Tom Omnès

Portfolio personnel (BTS SIO option SISR) en **site statique d'une seule page**, avec une section de veille technologique alimentée chaque mois par un script IA.

- **Repo** : https://github.com/Tomissh/portfolio-bts-sisr
- **En ligne** : https://tomissh.github.io/portfolio-bts-sisr/ (GitHub Pages, branche `main`)
- **Dossier local** : `C:\dev\portefolio` (clone de travail depuis le 2026-10-23). L'ancien clone `C:\Users\tomom\Proton Drive\tom.omnes\My files\CN` est identique au commit `64834bc` et n'est plus utilisé.

## Contenu du dépôt

| Fichier / dossier | Rôle |
|---|---|
| `index.html` | **Tout le site** : HTML, CSS (`<style>` inline) et JS (`<script>` en fin de page). Bootstrap 5.3.2 via CDN jsDelivr. |
| `Style.css` | Reliquat minimal (`#PhT`, photo de profil) |
| `images/PhotoTom.jpg` | Photo de profil |
| `documents/CV-Tom-Omnes.pdf` | CV (bouton « CV » du header) |
| `documents/E5-Tableau-de-synthese.pdf` | Tableau de synthèse de l'épreuve E5 (section Alternance) |
| `images/logo-isi.svg` | Logo iSi Solutions (section Alternance) |
| `data/veille.json` | **Contenu de la veille** : une entrée par mois (chargée par la page) |
| `update_veille.py` | Prépare la veille du mois précédent (Claude + web search) et l'ajoute à `data/veille.json` |
| `.github/workflows/veille.yml` | Lance le script le 1er de chaque mois à 7h UTC, commite et publie (+ déclenchement manuel) |
| `.claude/launch.json` | Config de preview Claude Code : `portfolio-dev` (`python -m http.server 5500`). Ignoré par git (`.gitignore`), à recréer sur un nouveau clone. |

## Lancer en local

```bash
python -m http.server 5500
```

Puis ouvrir http://localhost:5500. Pas de build : chaque push sur `main` est publié par GitHub Pages.

## Sections de `index.html` (ancres)

`#top` (hero), `#propos` (photo + présentation, compétences, centres d'intérêt avec le parcours handball), `#parcours` (timeline verticale), `#alternance` (iSi Solutions, poste de technicien support, + lien PDF E5), `#projets` (3 projets de formation avec statut « Réalisé » / « En cours » ; popup de détail remplie à partir du `.projet-detail` de la carte cliquée), `#veille` (carrousel de cartes mensuelles générées depuis `data/veille.json`), `#contact` (cartes Email et Localisation).

Le JS gère : le lien actif de la nav au scroll, les animations d'apparition (`IntersectionObserver`), la timeline, l'effet au survol de la souris (`pointermove`), le carrousel de compétences, le chargement et le carrousel de veille, les modales et l'année du footer.

## Veille technologique (thème : souveraineté numérique)

### Format des données

`data/veille.json` est un tableau, du mois le plus récent au plus ancien :

```json
{
  "mois": "2026-11",
  "resume": "2 phrases de synthèse du mois",
  "themes": ["Cyber", "Réglementation"],
  "actus": [
    { "titre": "…", "date": "2026-11-17", "source": "L'Usine Digitale", "lien": "https://…", "resume": "…" }
  ]
}
```

- Une carte par mois ; un clic ouvre la liste de ses actualités avec leurs liens.
- Chaque actu est classée dans le **mois où elle s'est produite** (`date` en `AAAA-MM-JJ`, ou `AAAA-MM`).
- Thèmes possibles (couleurs des tags) : RGPD, Cloud, IA, Cyber, Réglementation, Identité, Infra.
- Le texte est inséré avec `textContent` (pas de HTML) et seuls les liens `http(s)` sont affichés.
- Modifier à la main = éditer le JSON puis committer. Le site doit être servi en HTTP (`fetch`) : en ouvrant `index.html` directement depuis le disque, la veille ne se charge pas.

### Pipeline automatique (publication directe)

1. Le 1er du mois à 7h UTC, `veille.yml` exécute `update_veille.py` (Python 3.11, `pip install anthropic`).
2. Le script traite le **mois précédent** : Claude (`claude-opus-5-5`) fait jusqu'à 8 recherches web sur les sources de confiance seulement (ANSSI/cyber.gouv.fr, CNIL, Légifrance, europa.eu, numerique.gouv.fr, Silicon, LeMondeInformatique, L'Usine Digitale, Next) et renvoie le mois au format JSON.
3. Contrôles avant écriture : actus datées du bon mois, liens sur les domaines autorisés et joignables (403 accepté, certains sites bloquent les robots), au moins 2 actus valides. Sinon le job échoue et **rien n'est publié**.
4. Le mois est fusionné dans `data/veille.json` (un mois existant est remplacé), commité par `github-actions[bot]` sur `main`, puis le déploiement Pages est relancé.

Relancer un mois à la main : onglet Actions → « Veille Souverainete Numerique » → *Run workflow*, champ `mois` = `AAAA-MM` (vide = mois précédent).

Secret GitHub nécessaire : `ANTHROPIC_API_KEY` (web search activé dans la Console Anthropic). Les anciens secrets `EMAIL_FROM`, `EMAIL_TO`, `EMAIL_PASSWORD` ne servent plus et peuvent être supprimés. Coût estimé : quelques dizaines de centimes par mois.

Le commit mensuel garde le dépôt actif : GitHub ne désactive plus le workflow pour inactivité (60 jours sans commit).

## Contact

Pas de formulaire : deux cartes (Email de l'école en `mailto:`, Localisation). L'année du footer est mise à jour par le JS (`#year`).

## État (au 2026-12-09)

Fait : photo, À propos (compétences, handball), Parcours, Alternance (logo iSi Solutions), Projets (AD, serveur de fichiers, FOG + OPNsense), veille mensuelle de janvier à novembre 2026 avec publication automatique, Contact sous forme de cartes (formulaire et faux numéro retirés).

À faire / à vérifier :
- [ ] Contact : ajouter une carte LinkedIn quand l'URL du profil sera connue.
- [ ] Tableau de synthèse E5 : à remplir plus tard (le PDF actuel est le modèle vide).
- [ ] Vérifier le premier passage automatique de la veille le 1er janvier 2027 (mois de décembre).

## Conventions

- Site 100 % en français.
- Tout reste dans `index.html` (pas de framework, pas de build). Garder Bootstrap via CDN.
- Commits en anglais, style « Add … / Update … / Fix … ».
