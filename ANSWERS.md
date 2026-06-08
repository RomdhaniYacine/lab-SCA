# Réponses aux questions du TP — Lab SCA (gitleaks)

---

## Étape 1 — Détecter un secret dans le code

### Q1 : Que détecte gitleaks ?

```
Finding:     STRIPE_SECRET = "sk_live_****REDACTED****"   # clé fictive Stripe
RuleID:      stripe-access-token
Entropy:     4.750000
File:        app/config.py
Line:        6
Commit:      d10683eb50abb6f1eacc5194b022356887fcdb55
Author:      RomdhaniYacine
Date:        2026-06-08T19:47:01Z
```

**Type de secret détecté :** `stripe-access-token` (token Stripe de type live key)  
**Fichier incriminé :** `app/config.py`, ligne 6  
**Commit incriminé :** `d10683eb50abb6f1eacc5194b022356887fcdb55`  
**Message du commit :** `Add API key and Stripe integration`

Note : la clé AWS fictive `AKIAIOSFODNN7EXAMPLE` est une clé d'exemple trop connue pour déclencher une alerte — gitleaks la reconnaît et l'exclut pour éviter les faux positifs. En production, une vraie clé AWS déclencherait la règle `aws-access-token`.

### Q2 : Quel code de sortie renvoie gitleaks ?

```
Exit code: 1
```

- **`0`** = aucun secret trouvé — pipeline CI continue
- **`1`** = au moins un secret trouvé — pipeline CI échoue et bloque le déploiement

C'est exactement ce code de sortie que la CI (GitHub Actions, GitLab CI...) utilise pour décider de faire échouer (`exit 1`) ou de continuer (`exit 0`) un build.

---

## Étape 2 — Prévenir : bloquer le commit avant qu'il n'arrive

### Q : Le commit aboutit-il ? Que se passe-t-il ?

**Non, le commit est bloqué.** Voici la sortie du hook :

```
[gitleaks] Scanning staged changes for secrets...

Finding:     INTERNAL_TOKEN = "ghp_****REDACTED****"
RuleID:      github-pat
Entropy:     4.971928
File:        app/routes.py
Line:        3

leaks found: 1

Commit bloque : un ou plusieurs secrets ont ete detectes.
    Retirez les secrets avant de committer.
Exit code: 1
```

**Mécanisme :** Le hook `.git/hooks/pre-commit` exécute `gitleaks protect --staged` avant
chaque commit. Si gitleaks retourne un code de sortie non nul (`1`), git interprète
le hook comme un échec et abandonne le commit — aucune donnée n'est écrite dans l'historique.

**Avantage clé :** Le secret n'a *jamais quitté le poste du développeur*. Il n'existe
ni dans l'historique local, ni dans le dépôt distant.

---

## Étape 3 — La vérité qui dérange : le secret est toujours dans l'historique

### Q1 : gitleaks trouve-t-il encore un secret ? Dans quel commit ?

**Oui.** Malgré le commit correctif `Fix: load secrets from environment variables`,
gitleaks détecte toujours le secret Stripe dans le commit `d10683eb` :

```
Finding:     STRIPE_SECRET = "sk_live_****REDACTED****"
Commit:      d10683eb50abb6f1eacc5194b022356887fcdb55
3 commits scanned.
leaks found: 1
Exit code: 1
```

### Q2 : Comment l'expliquer ?

Git ne stocke pas des "diffs" mais des **snapshots** (instantanés) de l'état complet
de chaque fichier. Chaque commit est un objet immuable dans le DAG (Directed Acyclic Graph)
de l'historique.

```
Commit 1 (1afcad1)  →  app/config.py : propre
Commit 2 (d10683e)  →  app/config.py : contient sk_live_4eC39...  ← snapshot permanent
Commit 3 (888dcda)  →  app/config.py : propre (os.getenv)
```

Supprimer une ligne ajoute un **nouveau snapshot propre** (commit 3), mais le
**snapshot compromis** (commit 2) reste intact et accessible via `git show d10683e:app/config.py`.
`git log`, `git checkout`, ou un simple `git clone` reconstituent l'intégralité de cet historique.

---

## Étape 4 — Remédiation : que faire face à un secret leaké ?

### 1. Rotation immédiate (action prioritaire)

**C'est la seule action qui neutralise réellement le risque.**
Un secret committé puis poussé doit être considéré comme *compromis*, même s'il est
supprimé dans la foulée :
- D'autres personnes ont peut-être cloné le dépôt
- Le dépôt a peut-être été indexé (GitHub, miroirs, outils d'audit tiers)
- Des logs de CI ont peut-être capturé la valeur

**Action concrète :** Révoquer la clé côté fournisseur (AWS IAM, Stripe Dashboard,
GitHub Settings...) et en générer une nouvelle immédiatement.

### 2. Nettoyer l'historique (limitation de dégâts)

Possible *après* la rotation, pour réduire la surface d'exposition future :

- **`git filter-repo`** (recommandé) :
  ```bash
  pip install git-filter-repo
  git filter-repo --path app/config.py --invert-paths  # supprime le fichier de tout l'historique
  # ou plus ciblé :
  git filter-repo --replace-text <(echo 'sk_live_****REDACTED****==>REDACTED')
  ```

- **BFG Repo-Cleaner** : alternative plus simple pour les gros dépôts

**Coût élevé :** La réécriture de l'historique modifie tous les hashes de commits.
Tous les clones existants deviennent incohérents et doivent être refaits (`git clone`
à nouveau). Sur un dépôt partagé, cela force une coordination avec toute l'équipe.

### 3. La prévention : la seule vraie solution

```
  Développeur                  Dépôt distant
      │                             │
   git add                          │
      │                             │
   git commit ──→ [pre-commit hook] │
                    gitleaks         │
                    protect          │
                    --staged         │
                      │              │
               SECRET DÉTECTÉ        │
               → commit bloqué       │
               ← développeur corrige │
                                     │
   git commit ──────────────────→ OK │
```

Le meilleur secret leaké est celui qui n'a jamais quitté le poste du développeur.
Un hook bloquant le coût est quasi nul (millisecondes) ; une fuite en production
peut valoir une compromission d'infrastructure, un incident de sécurité, et une
procédure de gestion de crise.

**Variante entreprise recommandée :** utiliser le framework `pre-commit` avec un
`.pre-commit-config.yaml` versionné dans le dépôt — le hook est alors partagé
automatiquement par toute l'équipe via `pre-commit install`.

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/gitleaks/gitleaks
    rev: v8.30.1
    hooks:
      - id: gitleaks
```

---

## Récapitulatif des livrables

| Étape | Commande | Résultat |
|-------|---------|---------|
| 1 — Scan initial | `gitleaks detect --source . --verbose` | `stripe-access-token` trouvé, commit `d10683e` |
| 1 — Exit code | `echo $?` | `1` (secret présent) |
| 2 — Hook | `git commit -m "Add payment integration"` | Bloqué — `github-pat` détecté dans `routes.py` |
| 3 — Persistance | `gitleaks detect --source . --verbose` | Secret Stripe toujours présent dans `d10683e` |
| 3 — Exit code | `echo $?` | `1` (historique compromis) |
