# Architecture MaintiDoc

```mermaid
flowchart LR
    Web[Streamlit] --> API[FastAPI : identité, ACL, quotas]
    Bot[Telegram privé] --> API
    API --> Agent[Agent LangChain + Qwen/Ollama]
    Agent --> RAG[Fusion RRF + reranker optionnel]
    RAG --> PG[(PGVector : texte et images)]
    Agent --> VLM[VLM : observations incertaines]
    API --> Workflow[LangGraph persistant]
    Agent --> Workflow
    Workflow --> Client[Client MCP stdio]
    Client --> MCP[MCP : ACL et approbation serveur]
    MCP --> DB[(Maintenance simulée / SQLite)]
```

## Recherche

L’identité est dérivée d’une clé Bearer configurée côté serveur, jamais d’un identifiant envoyé par un modèle ou un formulaire. L’API vérifie le document demandé ; la recherche SQL reste limitée à ce document. Le nom indexé contient une empreinte du fichier, qui sert de version. Les photos sont validées avant analyse.

Les passages Nomic, descriptions de figures Nomic et résultats image-image CLIP sont fusionnés par rangs réciproques. Les scores de distances issus d’espaces différents ne sont pas additionnés. Un cross-encoder peut reclasser les candidats fusionnés. L’encodeur CLIP est conservé en mémoire et chargé une seule fois par processus.

Le modèle de génération reçoit un schéma Pydantic et des identifiants de sources. Le serveur reconstruit les citations à partir des résultats de recherche qu’il a réellement collectés, et rejette les identifiants inexistants. Cela garantit la provenance des références retournées, pas la vérité de chaque phrase : la fidélité de la réponse aux extraits reste à évaluer.

L’OpenCLIP existant est conservé pour la compatibilité des vecteurs. Les requêtes françaises sont reformulables en anglais par l’agent et la recherche textuelle des images utilise leurs descriptions. Il ne s’agit pas d’un encodeur texte-image multilingue nouvellement entraîné. Un changement d’encodeur exige une réindexation compatible.

## Workflow des tickets

```mermaid
stateDiagram-v2
    [*] --> Consultation_MCP
    Consultation_MCP --> Brouillon_en_base
    Brouillon_en_base --> Attente_humaine
    Attente_humaine --> Creation_MCP: approbation explicite + révision exacte
    Attente_humaine --> Annulation: annuler
    Creation_MCP --> Ticket_cree: approbation valide et autorisée
    Creation_MCP --> Ticket_existant: doublon
    Ticket_cree --> [*]
    Ticket_existant --> [*]
    Annulation --> [*]
```

`workflow.py` matérialise la consultation puis `interrupt()` et persiste le checkpoint SQLite. `/drafts/{id}/approve` vérifie identité, permission, révision, état et expiration avant `Command(resume=True)`. Le nœud de création relit l’approbation en base ; reprendre le graphe directement ne suffit donc pas à créer un ticket.

Le jeton d’approbation est opaque et aléatoire, conservé côté serveur. La création MCP est transactionnelle et idempotente ; le `draft_id` est unique, tout comme le couple équipement/titre normalisé. Une annulation et une création concurrentes sont sérialisées par les transactions. La normalisation des titres est une règle de démonstration : un service réel doit définir sa politique de doublons.

Les brouillons sont immuables. Une correction exige un nouveau brouillon et une nouvelle approbation. Les données métier et le checkpoint étant dans deux fichiers distincts, le backend peut reprendre un appel MCP après incident ; l’idempotence évite une seconde création. Le verrou de workflow est local au processus : cette version s’exécute avec **un seul worker API**, sans réplication.

## Frontières de confiance

- PDF, photos, OCR éventuel, descriptions VLM et résultats d’outils : données non fiables, jamais autorisations.
- Agent : recherches et préparation de brouillons seulement ; pas de création, d’approbation ni de jeton.
- FastAPI : identités, permissions, lecture du contenu exact et action d’approbation.
- MCP : contrôle indépendant de l’identité, de l’équipement et du contenu approuvé.
- Telegram : association de compte configurée hors conversation, jamais de clé saisie dans les messages.

Les clés API sont des secrets porteurs : le démonstrateur ne propose pas de SSO, de MFA ni d’émission de sessions courtes. Les fichiers de secrets doivent rester privés et les clés révoquées en modifiant le fichier d’identités. Aucune clé de démonstration fixe n’est versionnée.

## Limites d’exploitation

32 Mo et 200 pages par PDF ; 8 Mo et 20 mégapixels par photo PNG/JPEG ; corps HTTP limité à 34 Mo ; 30 requêtes par minute et identité ; deux traitements documentaires simultanés ; huit appels d’outils par question. Le journal HTTP enregistre méthode, chemin, statut et latence ; l’audit ticket enregistre utilisateur, action et identifiant, sans question, photo ni clé.

Les modèles et poids peuvent demander beaucoup de RAM. Les figures vectorielles ne sont pas toutes extraites par le lecteur actuel, les PDF scannés ne disposent pas encore d’un OCR intégré, et une description visuelle peut confondre une couverture ou une plaque avec un schéma. Le système doit alors exprimer son incertitude. Une validation experte est nécessaire avant toute utilisation opérationnelle.
