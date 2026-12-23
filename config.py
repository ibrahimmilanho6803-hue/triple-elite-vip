# Configuration Triple Elite VIP
#
# Ce fichier centralise les réglages NON secrets utilisés par les autres modules.
# Les vrais secrets (clés API, mots de passe) ne sont JAMAIS ici : ils vivent
# uniquement dans les variables d'environnement (voir .env.example et render.yaml).

import datetime
import os
import re


def parse_email_list(raw):
    """Adresses séparées par des virgules, des points-virgules ou des espaces -> ensemble en minuscules."""
    return frozenset(part.lower() for part in re.split(r"[,;\s]+", raw or "") if part)


def parse_float(raw, default, minimum, maximum):
    """Nombre décimal (virgule ou point) lu dans une variable d'environnement, compris entre `minimum` et `maximum` ;
    `default` si la variable est absente, illisible ou hors de ces bornes (une faute de frappe ne doit jamais fausser les cotes)."""
    try:
        number = float(str(raw).strip().replace(",", "."))
    except (TypeError, ValueError):
        return default
    return number if minimum <= number <= maximum else default


def load_env_file(path=".env"):
    """Lit un fichier .env (CLE=valeur, une par ligne) et définit les variables d'environnement
    absentes. Pratique en local ; sur Render, les variables viennent du tableau de bord et ce
    fichier n'existe pas. Une variable déjà définie n'est jamais écrasée. Renvoie le nombre
    de variables chargées."""
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return 0
    loaded = 0
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        name = name.strip().removeprefix("export ").strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        if name and value and name not in os.environ:       # une valeur vide (« CLE= ») ne définit rien
            os.environ[name] = value
            loaded += 1
    return loaded


if not os.environ.get("TEV_NO_DOTENV"):
    load_env_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

# --- Championnats suivis (nom affiché -> id TheSportsDB) ---
# Douze compétitions : les jours de trêve internationale (ou de calendrier incomplet chez TheSportsDB), les autres
# compensent, et plus il y a de matchs chaque jour, moins les mêmes équipes reviennent d'un combiné à l'autre.
# Le nom affiché sert de clé partout (base des matchs, historique, cotes : voir ComboGenerator.LEAGUE_TO_ODDS_SPORT) :
# changer un nom ici change seulement ce que le client lit, mais il faut alors le changer aussi dans cette table.
# Les compétitions entre équipes de championnats différents n'ont pas de « repère statistique » (voir dossier.py) : les buts
# marqués dans un championnat ne se comparent pas à ceux d'un autre.
INTERNATIONAL_COMPETITIONS = ("Ligue des champions",)

LEAGUES = {
    "Premier League": "4328",
    "La Liga": "4335",
    "Bundesliga": "4331",
    "Ligue 1": "4334",
    "Serie A": "4332",
    "Ligue des champions": "4480",
    "Premier-Liga (Russie)": "4355",
    "Eredivisie (Pays-Bas)": "4337",
    "Primeira Liga (Portugal)": "4344",
    "Pro League (Belgique)": "4338",
    "Süper Lig (Turquie)": "4339",
    "Superliga (Danemark)": "4340",
}

# Ce que la page d'accueil montre pour chaque compétition de LEAGUES : (nom court, pays). Un test vérifie qu'aucune n'est oubliée.
LEAGUE_CARDS = {
    "Premier League": ("Premier League", "Angleterre"),
    "La Liga": ("La Liga", "Espagne"),
    "Bundesliga": ("Bundesliga", "Allemagne"),
    "Ligue 1": ("Ligue 1", "France"),
    "Serie A": ("Serie A", "Italie"),
    "Ligue des champions": ("Ligue des champions", "Europe"),
    "Premier-Liga (Russie)": ("Premier-Liga", "Russie"),
    "Eredivisie (Pays-Bas)": ("Eredivisie", "Pays-Bas"),
    "Primeira Liga (Portugal)": ("Primeira Liga", "Portugal"),
    "Pro League (Belgique)": ("Pro League", "Belgique"),
    "Süper Lig (Turquie)": ("Süper Lig", "Turquie"),
    "Superliga (Danemark)": ("Superliga", "Danemark"),
}

# --- Stockage local (historique des matchs, combinés générés, cache) ---
# Sans disque persistant sur Render, DATA_DIR vaut "." (dossier de l'appli) : tout
# est perdu à chaque redéploiement. Sur Render, attache un disque persistant et
# définis DATA_DIR sur son chemin (ex. "/var/data").
DATA_DIR = os.environ.get("DATA_DIR") or "."
DB_PATH = os.path.join(DATA_DIR, "triple_elite.db")
RESULTS_DIR = os.path.join(DATA_DIR, "results")   # un fichier JSON par génération
CACHE_DIR = os.path.join(DATA_DIR, "cache")       # combinés et travail de chaque client, quota, analyses de l'IA gardées

# --- TheSportsDB ---
# "123" est la clé de test publique et partagée de TheSportsDB (limitée ; l'ancienne clé "3" est désactivée). Définis
# SPORTSDB_API_KEY sur Render avec ta propre clé pour un accès stable.
SPORTSDB_API_KEY = os.environ.get("SPORTSDB_API_KEY") or "123"

# --- Génération des combinés ---
TARGET_ODDS = 2.50          # cote totale minimale d'un combiné
MIN_CONFIDENCE = 65         # confiance minimale (%) pour qu'un pronostic soit retenu
# Cote minimale d'UN pari. En dessous, le pari ne vaut pas d'être joué : « Victoire ou nul » d'un grand favori à 1,03 ne rapporte
# presque rien, et beaucoup de bookmakers refusent les paris trop bas dans un combiné. Le programme s'en servait pourtant de
# « bouche-trou » : un pari presque sûr fait monter la chance annoncée d'un combiné sans rien ajouter à sa cote (il atteignait
# 2,50 grâce aux deux autres). Aucun pari plus bas n'est plus proposé, qu'il vienne des bookmakers ou d'une estimation.
# Mesuré par simulation : avec les vraies cotes, sans plancher, 45 à 70 % des combinés contenaient un pari à moins de 1,20 ;
# avec 1,25 plus aucun, et les trois combinés restent possibles à chaque génération. 1,25 garde les paris jusqu'à ~74 % de chance
# (cote estimée ≈ 1,25) et écarte les plus sûrs. Modifiable dans Render > Environment (MIN_LEG_ODDS=1.30, par exemple) ;
# 1 supprime le plancher.
MIN_LEG_ODDS = parse_float(os.environ.get("MIN_LEG_ODDS"), 1.25, 1.0, 2.0)
MAX_COMBOS_RETOURNES = 3    # nombre de combinés renvoyés au client
# Variété des pronostics. Un « genre » de pari est ce que le client lit, sans l'équipe concernée : « Plus de 1,5 but dans le match »,
# « A gagne ou match nul » (pour l'une comme pour l'autre équipe), « A : plus de 0,5 but » (idem)... voir markets.genre_of. Dans les
# combinés d'une même génération, chaque pronostic dont le genre figure déjà retire ce nombre de points à la note de l'ensemble
# (la note d'un combiné est sa probabilité de réussite en %, de 25 à 40 environ) : la composition préfère un autre genre de pari tant
# qu'il ne coûte pas plus que cela en probabilité. Sans cette pénalité, elle reprenait partout les mêmes paris, les plus probables.
# 0 la supprime. Modifiable dans Render > Environment (GENRE_REPEAT_PENALTY=5, par exemple : moins de variété, des combinés un peu
# plus probables).
GENRE_REPEAT_PENALTY = parse_float(os.environ.get("GENRE_REPEAT_PENALTY"), 8.0, 0.0, 50.0)
MATCHS_PAR_GENERATION = 18  # matchs du jour analysés au plus pour une génération, tous championnats confondus. Quand il y en
                            # a davantage (douze compétitions), un match de chaque championnat passe avant le deuxième de
                            # chacun, et ainsi de suite (voir variety.choose_pool). C'est ce qui borne le temps d'une
                            # génération et la dépense d'IA. Les combinés ne portent que sur les matchs du JOUR (jour UTC)
                            # qui n'ont pas encore commencé.

# Nombre de pronostics conservés par match au moment de composer les combinés
# (les plus cotés parmi ceux qui atteignent la confiance minimale). Avec 18 matchs,
# 10 laisse assez de choix sans faire exploser le nombre de combinaisons.
MAX_PREDICTIONS_PAR_MATCH = 10

# Variété : ne pas redonner les mêmes équipes. Chaque génération part des matchs que CE client n'a pas encore reçus
# aujourd'hui, puis des matchs que le moins de clients ont reçus. Pour composer les combinés, un pronostic est pénalisé
# (la note d'un combiné est sa probabilité de réussite en %, de 10 à 40 environ, plus de petits bonus) :
VARIETY_SEEN_PENALTY = 40.0     # par pronostic dont le match a déjà été donné à CE client aujourd'hui : quasi interdit,
                                # permis seulement quand les matchs du jour ne suffisent pas à faire autrement ; toujours bien
                                # au-dessus du maximum de la pénalité suivante (VARIETY_SERVED_PENALTY × 3 clients)
VARIETY_SERVED_PENALTY = 6.0    # par pronostic, pour chaque AUTRE client qui a reçu ce match aujourd'hui (3 au plus comptés) :
                                # des clients différents reçoivent des matchs différents tant que le jour en compte assez, sans
                                # qu'aucun match soit interdit (mesuré par simulation : la chance de réussite moyenne ne bouge
                                # pas) ; 0 la supprime

# Durée (minutes) pendant laquelle les combinés d'un client restent affichés chez LUI (s'ils sont plus anciens, ou si un de
# leurs matchs a commencé, le bouton « Générer » revient). Les combinés d'un client ne s'affichent jamais chez un autre.
CACHE_MINUTES = 180

# Ce que toutes les générations partagent, pour que la dépense d'IA ne grandisse pas avec le nombre de clients :
ANALYSIS_CACHE_MINUTES = 720    # l'estimation de l'IA pour un match est gardée ce temps (les données ne bougent pas dans la
                                # journée : un match du jour est analysé UNE fois, pas une fois par client)
MATCHDAY_CACHE_SECONDS = 300    # les matchs du jour sont relus chez TheSportsDB au plus toutes les 5 minutes
COLLECT_CACHE_MINUTES = 60      # les derniers résultats (forme des équipes) sont collectés au plus une fois par heure
AI_RETRY_AFTER_SECONDS = 60     # après une analyse IA sans réponse, les autres générations n'insistent pas avant ce délai

# Plafond de générations par jour, tous clients confondus, qui ont réellement appelé l'IA payante (une génération servie
# entièrement par les analyses déjà faites ne compte pas). Filet de sécurité contre un emballement : au-delà, plus aucune
# génération ne part jusqu'à demain. Un client en lance 2 au plus par jour, et chaque match n'est analysé qu'une fois.
MAX_GENERATIONS_PAR_JOUR = 60

# Générations que CHAQUE client peut lancer par jour (jour UTC). Seul le clic qui démarre réellement une analyse compte :
# réafficher des combinés déjà prêts, un jour sans match ou une génération en échec ne consomment rien. Le compteur est
# gardé en base (table generation_usage) : il survit aux redéploiements.
CLIENT_GENERATIONS_PER_DAY = 2

# Une génération « en cours » depuis plus longtemps est considérée comme perdue
# (redémarrage du serveur...) et peut être relancée.
JOB_MAX_SECONDS = 300


def parse_hour(raw):
    """Heure entière 0-23 lue dans une variable d'environnement ; None si absente ou invalide."""
    try:
        hour = int(str(raw).strip())
    except (TypeError, ValueError):
        return None
    return hour if 0 <= hour <= 23 else None


# --- Pages publiques : résultats réels (/resultats) et combiné gratuit du jour (/gratuit) ---
# Le combiné gratuit est UN SEUL des combinés de la dernière génération AUTOMATIQUE (celui dont la chance estimée est la plus
# élevée) : jamais d'une génération d'abonné, dont les combinés sont les siens.
# Les autres restent le produit payant : jamais montrés. FREE_PICK_ENABLED=0 (Render > Environment) retire la page
# /gratuit et ses liens sans nouveau déploiement.
FREE_PICK_ENABLED = os.environ.get("FREE_PICK_ENABLED", "1").strip().lower() not in ("0", "false", "non", "no", "off")
FREE_PICK_MAX_AGE_HOURS = 24      # une génération plus ancienne ne fournit plus de combiné gratuit
FREE_PICK_MARGIN_MINUTES = 15     # ni un combiné dont un match commence dans moins de ce délai


def parse_seconds(raw, default, maximum=600):
    """Nombre entier de secondes (0 à `maximum`) lu dans une variable d'environnement ; `default` si absent ou invalide."""
    try:
        seconds = int(str(raw).strip())
    except (TypeError, ValueError):
        return default
    return seconds if 0 <= seconds <= maximum else default


# --- Rapidité de la barre de navigation du bas ---
# Les pages publiques (accueil, résultats, combiné gratuit, conditions) sont identiques pour tout le monde : le navigateur
# du visiteur peut les réutiliser pendant ce nombre de secondes (en-tête « Cache-Control: private, max-age=... »), et les
# boutons de la barre préchargent discrètement leurs voisines. Un bouton touché dans la minute qui suit s'ouvre alors sans
# attendre le réseau (~0,2 à 0,5 s gagnés par page sur une connexion mobile). Tout le reste (espace client, connexion,
# paiement, API) n'est JAMAIS gardé. 0 = désactivé : plus de mémorisation ni de préchargement (PUBLIC_PAGE_CACHE_SECONDS=0
# dans Render > Environment suffit, sans nouveau déploiement).
PUBLIC_PAGE_CACHE_SECONDS = parse_seconds(os.environ.get("PUBLIC_PAGE_CACHE_SECONDS"), 60)

# Génération automatique quotidienne (daily_generation.py). Les combinés d'un abonné sont les siens : seule cette génération
# alimente le combiné gratuit, et elle fait avancer l'historique public même les jours où aucun abonné ne clique.
# DÉSACTIVÉE par défaut : chaque génération est un appel payant à l'IA.
# AUTO_GENERATE_HOUR = heure UTC (0 à 23) à partir de laquelle la génération du jour peut partir ; absente = désactivée.
AUTO_GENERATE_HOUR = parse_hour(os.environ.get("AUTO_GENERATE_HOUR"))
AUTO_GENERATE_MAX_ATTEMPTS = 3    # tentatives par jour (une panne de l'IA ne doit pas multiplier les appels payants)

# --- Cotes ---
# Quand aucune vraie cote n'est disponible (ODDS_API_KEY absente, ou pari non coté
# par the-odds-api), la cote est ESTIMÉE à partir de la probabilité : (1 - marge) / p.
# La marge imite celle d'un bookmaker (les cotes réelles sont plus basses que 1/p).
ODDS_MARGIN = 0.07

# Bookmaker de RÉFÉRENCE : celui chez qui jouent les clients (1xBet). Sa cote s'affiche, sans « ≈ », quand il cote le pari ; sinon
# la cote reste indicative (médiane des autres bookmakers, ou estimation) et porte le signe « ≈ » : le client sait qu'elle peut
# différer de ce qu'il verra chez lui. C'est la clé du bookmaker chez the-odds-api (liste : the-odds-api.com/sports-odds-data/
# bookmaker-apis.html) : « onexbet » est 1xBet, de la région « eu » que nous demandons déjà, donc sans crédit en plus.
# Variable ODDS_BOOKMAKER (Render > Environment) : absente = 1xBet ; VIDE = aucun bookmaker de référence, la médiane de tous les
# bookmakers fait foi, sans « ≈ » (le comportement d'avant la version 2.4.1).
ODDS_BOOKMAKER_ALIASES = {"1xbet": "onexbet"}
ODDS_BOOKMAKER_LABELS = {"onexbet": "1xBet"}


def parse_bookmaker(raw, default):
    """Clé the-odds-api du bookmaker de référence lue dans l'environnement, en minuscules (« 1xBet » est accepté pour
    « onexbet »). `default` si la variable est absente, "" si elle est vide (aucun bookmaker de référence)."""
    if raw is None:
        return default
    key = str(raw).strip().lower()
    return ODDS_BOOKMAKER_ALIASES.get(key, key)


ODDS_BOOKMAKER = parse_bookmaker(os.environ.get("ODDS_BOOKMAKER"), "onexbet")
ODDS_BOOKMAKER_LABEL = ODDS_BOOKMAKER_LABELS.get(ODDS_BOOKMAKER, ODDS_BOOKMAKER)       # nom lu par le client

# --- IA ---
IA_MODEL = os.environ.get("ANTHROPIC_MODEL") or "claude-sonnet-5-5"
# Modèles de repli, essayés dans l'ordre si l'API répond « modèle introuvable » (nom erroné, modèle retiré) :
# mieux vaut un modèle un peu plus ancien qu'un site qui ne génère plus rien. Le premier qui répond est gardé.
IA_FALLBACK_MODELS = ("claude-sonnet-5", "claude-sonnet-4-5")
IA_BATCH_SIZE = 3           # matchs par appel (appels faits en parallèle)
IA_MAX_PARALLEL = 5         # appels simultanés maximum
IA_MAX_ATTEMPTS = 2         # tentatives par lot
# L'IA écrit maintenant une analyse de quelques phrases AVANT ses chiffres (voir analyzerv2.PROMPT_HEADER) : la réponse est
# plus longue (~1 400 jetons pour 3 matchs au lieu de ~400), donc plus de temps et de marge avant d'être coupée.
IA_TIMEOUT = 75.0           # secondes par appel
IA_MAX_TOKENS = 4000
# Quand l'API répond « trop de requêtes » (429) ou « surchargée » (529), on patiente le temps qu'elle indique (au plus ce
# nombre de secondes) puis on réessaie, au plus IA_RATE_LIMIT_RETRIES fois par lot ; ces attentes ne comptent pas comme une
# tentative ratée. Sans cela, deux générations rapprochées épuisaient la limite de débit de l'API et échouaient toutes les deux.
IA_RATE_LIMIT_MAX_WAIT = 20
IA_RATE_LIMIT_RETRIES = 3
# Version du texte envoyé à l'IA. Une estimation gardée par une autre version n'est pas réutilisée (voir shared_data.py) :
# après un changement de la méthode d'analyse, les matchs sont ré-analysés avec la nouvelle, pas servis par l'ancienne.
AI_PROMPT_VERSION = 2
# L'IA voit-elle aussi les cotes des bookmakers (marge retirée) ? Elles intègrent les compositions, blessés et suspendus
# que nous n'avons pas, et empêchent l'IA de s'écarter du marché sans raison. Désactivé par défaut : à activer en connaissance
# de cause (variable AI_SEES_MARKET=1 dans Render > Environment : un redémarrage suffit, le code ne change pas). Sans
# ODDS_API_KEY, aucun effet.
AI_SEES_MARKET = os.environ.get("AI_SEES_MARKET", "0").strip().lower() in ("1", "true", "oui", "yes", "on")

# --- Sécurité des comptes clients ---
LOGIN_MAX_ATTEMPTS = 8      # échecs de connexion tolérés par e-mail...
LOGIN_WINDOW_SECONDS = 900  # ...sur cette durée (puis blocage temporaire)
SESSION_DAYS = 7            # durée de la session du navigateur

# La licence est revérifiée en base à chaque requête protégée, mais le verdict est
# gardé quelques secondes en mémoire (le navigateur interroge l'avancement toutes les
# secondes pendant une génération : inutile d'ouvrir autant de connexions à la base).
LICENSE_CACHE_SECONDS = 30
# Si la base de données est momentanément injoignable, un client dont la licence vient
# d'être vérifiée « active » garde l'accès pendant cette durée au lieu d'être éjecté.
LICENSE_GRACE_SECONDS = 900

# --- Paiement ---
# Limites anti-abus de la page de paiement (en mémoire, par processus) : chaque tentative de
# créer une facture compte pour l'e-mail saisi, l'adresse du visiteur et l'ensemble du site.
PAYMENT_MAX_PER_EMAIL = 5
PAYMENT_MAX_PER_IP = 15
PAYMENT_MAX_GLOBAL = 200
PAYMENT_WINDOW_SECONDS = 600
PAYDUNYA_TIMEOUT = 15              # secondes d'attente maximum d'une réponse PayDunya
# Mode test : avec les clés de TEST de PayDunya (« test_private_… »), les paiements sont fictifs. Pour qu'un visiteur ne
# puisse pas obtenir une vraie licence avec un faux paiement, seules ces adresses (variable PAYDUNYA_TEST_EMAILS, séparées
# par des virgules) peuvent alors commander. Liste vide : personne, tout achat est refusé tant que le mode test dure.
PAYDUNYA_TEST_EMAILS = parse_email_list(os.environ.get("PAYDUNYA_TEST_EMAILS"))
# Page de confirmation : tant que PayDunya ne confirme pas, elle se recharge toute seule
# (toutes les SUCCESS_REFRESH_SECONDS, au plus SUCCESS_REFRESH_MAX fois), puis invite à revenir.
SUCCESS_REFRESH_SECONDS = 4
SUCCESS_REFRESH_MAX = 15

# Moyens de paiement ANNONCÉS aux clients (accueil, FAQ, page de paiement). Ils doivent refléter ce que PayDunya propose
# RÉELLEMENT à ce compte marchand, sinon un client arrive chez PayDunya et n'y trouve aucun moyen de payer.
# Contrôlé sur la page de paiement PayDunya le 07/10/2026 : du Mobile Money dans ces six pays, aucune carte bancaire
# (ni pour les pays « Autres »). Ajouter un pays ici seulement après l'avoir vu sur cette page.
PAYMENT_COUNTRIES = ("Côte d’Ivoire", "Sénégal", "Bénin", "Togo", "Burkina Faso", "Cameroun")
# Passer à True quand PayDunya a activé les cartes internationales sur le compte ET qu'une carte apparaît sur sa page de
# paiement : les textes « carte bancaire » reviennent partout et l'avis « pas encore de carte » disparaît.
CARDS_ENABLED = False

# Paiement « à la main », provisoire, tant que PayDunya est en panne : la page de paiement affiche les numéros Mobile Money
# à la place du formulaire PayDunya, et la clé est créée avec generate_keys.py après vérification de l'argent reçu.
# Pour revenir à PayDunya : PAIEMENT_MANUEL=0 dans les variables du service de paiement.
MANUAL_PAYMENT = os.environ.get("PAIEMENT_MANUEL", "1").strip() != "0"
MANUAL_PAYMENT_NUMBERS = (("Wave ou Orange Money", "+225 07 68 03 99 39"), ("MTN Money", "+225 05 86 88 27 16"))
MANUAL_PAYMENT_DELAY_HOURS = 24

# --- E-mail de licence ---
# Gmail (SMTP) par défaut. ATTENTION : Render bloque les ports SMTP (25, 465, 587) sur les
# services de l'offre gratuite ; voir README (BREVO_API_KEY propose une alternative par HTTPS).
EMAIL_FROM_NAME = "Triple Elite VIP"
SMTP_HOST = os.environ.get("SMTP_HOST") or "smtp.gmail.com"
SMTP_PORT = int(os.environ.get("SMTP_PORT") or "587")
EMAIL_TIMEOUT = 20                 # secondes par tentative d'envoi
EMAIL_ATTEMPTS = 3                 # tentatives avant d'abandonner (attente croissante entre deux)

# --- Adresses publiques (modifiables par variables d'environnement) ---
# Le site de paiement est un service Render à part, mais il porte une adresse du domaine de la marque (CNAME Namecheap
# vers triple-elite-vip-paiement.onrender.com). L'ancienne adresse onrender.com répond toujours, comme secours.
SITE_URL = (os.environ.get("SITE_URL") or "https://triple-elite-vip.com").rstrip("/")
PAIEMENT_URL = (os.environ.get("PAIEMENT_BASE_URL") or "https://paiement.triple-elite-vip.com").rstrip("/")

# --- Produit / tarifs ---
PRODUCT_NAME = "Triple Elite VIP"
VERSION = "2.6.1"              # affichée par /health : permet de vérifier en ligne quelle version est déployée

# Prix des offres, en FCFA : c'est la monnaie de nos clients et la seule que PayDunya encaisse (Orange Money, MTN, Moov,
# Wave, carte : leur API ne propose aucune facture en euros). Ces montants sont affichés tels quels sur les pages de vente
# et de paiement, et transmis tels quels à PayDunya (voir paiement.py).
PRICE_WEEKLY_FCFA = 2000      # Pass 7 jours : l'essai à petit prix, un seul paiement, rien à résilier
PRICE_MONTHLY_FCFA = 6000     # Mensuel : tarif de lancement (voir LAUNCH_PRICE_UNTIL)
PRICE_YEARLY_FCFA = 39400     # Annuel

# Les équivalents en euros ne sont affichés qu'à titre indicatif (« ≈ 3 € »), pour les clients qui comptent en euros.
# Le FCFA est arrimé à l'euro à taux fixe.
FCFA_PER_EUR = 655.957

# Fin du tarif de lancement du mensuel. Tant que cette date n'est pas passée, les pages l'annoncent ; ensuite l'annonce
# disparaît toute seule (aucune mention périmée). Le prix, lui, ne change que si PRICE_MONTHLY_FCFA change : le monter
# après cette date est un choix à faire (None = ne jamais annoncer de tarif de lancement).
LAUNCH_PRICE_UNTIL = datetime.date(2026, 12, 31)

# --- Contact vendeur ---
SELLER_EMAIL = "tripleelitevip@gmail.com"

# --- Application Android (APK installé à la main, plus tard Google Play) ---
# Le site publie ces informations dans /.well-known/assetlinks.json (voir pwa.py) : c'est ce fichier qui prouve à Android
# que l'application et le site sont au même propriétaire, donc que l'application peut s'ouvrir sans barre d'adresse.
# Une empreinte SHA-256 par clé de signature (la clé de l'APK distribué directement ; plus tard, celle de Google Play).
# Une empreinte n'est pas un secret et ne permet de signer rien du tout : la clé elle-même (fichier .keystore) ne doit
# jamais être dans ce dépôt.
ANDROID_PACKAGE = "com.tripleelitevip.app"
ANDROID_CERT_FINGERPRINTS = (
    "9A:70:FF:F3:93:B9:30:85:6E:56:78:69:0D:1C:D6:DC:CF:37:B3:DC:28:62:CB:E2:96:3B:B5:F1:13:AC:B2:13",   # APK 1.0 (octobre 2026)
)
