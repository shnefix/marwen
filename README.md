# Plateforme PaaS privée — Proxmox · Terraform · Flask

Déployer une application web depuis un dépôt GitHub sur un conteneur LXC (ou une VM) Proxmox, en un clic,
depuis une interface web. Le backend Flask génère la configuration Terraform, crée la machine sur Proxmox,
puis s'y connecte en SSH pour installer le framework et lancer l'application derrière Nginx.

Frameworks pris en charge : **Flask, Django, Node.js, Laravel, site statique**.

---

## Sommaire

**Pour commencer : [Guide de lancement pas à pas](#guide-de-lancement-pas-à-pas)**

1. [Deux modes de fonctionnement](#1-deux-modes-de-fonctionnement)
2. [Prérequis](#2-prérequis)
3. [Récupérer le projet](#3-récupérer-le-projet)
4. [Lancer en mode démo (5 minutes, sans Proxmox)](#4-lancer-en-mode-démo-5-minutes-sans-proxmox)
5. [Lancer en mode réel (avec Proxmox)](#5-lancer-en-mode-réel-avec-proxmox)
6. [Utiliser l'interface](#6-utiliser-linterface)
7. [Dépôts de test qui fonctionnent](#7-dépôts-de-test-qui-fonctionnent)
8. [Dépannage](#8-dépannage)
9. [Structure, API et sécurité](#9-structure)

---

## Guide de lancement pas à pas

Ce guide suffit pour lancer le projet sous Windows 10/11. Les sections numérotées plus bas donnent le détail de chaque étape.

### A. Première fois : mode démo (sans Proxmox)

1. **Installer Python** depuis https://www.python.org/downloads/ en cochant **« Add python.exe to PATH »**, puis **Git** depuis https://git-scm.com/download/win.
2. **Ouvrir PowerShell** : touche Windows, taper `PowerShell`, Entrée.
3. **Vérifier l'installation** : chaque commande doit afficher un numéro de version.

   ```powershell
   python --version
   git --version
   ```

4. **Télécharger le projet** et entrer dans son dossier :

   ```powershell
   cd $HOME
   git clone https://github.com/shnefix/marwen.git
   cd marwen
   ```

5. **Lancer la démo** :

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\run_demo.ps1 -Port 5050
   ```

   Le premier lancement installe Flask : il faut Internet et patienter un peu. C'est prêt quand
   `Running on http://127.0.0.1:5050` s'affiche. **Laisser cette fenêtre ouverte** : la fermer arrête le projet.

6. **Ouvrir http://localhost:5050** : le badge **« Mode démo (simulation) »** doit être visible.
7. **Essayer un déploiement** avec ces valeurs, puis cliquer sur **Déployer** :

   | Champ | Valeur |
   |---|---|
   | Nom | `test-static` |
   | Dépôt GitHub | `https://github.com/cloudacademy/static-website-example` |
   | Branche | `master` |
   | Framework | Site statique |
   | Type de machine | Conteneur LXC |
   | Taille | Small |

   Le statut passe à **En ligne**. En démo, le lien affiché ne s'ouvre pas : aucune machine n'est réellement créée.

8. **Supprimer** l'application d'essai avant de passer au mode réel (les deux modes partagent la même liste),
   puis arrêter avec **Ctrl + C**.

### B. Première fois : mode réel (avec Proxmox)

À faire une seule fois, après avoir réussi la partie A. Prévoir de préférence un PC avec 16 Go de RAM.

- [ ] Installer Terraform : `winget install Hashicorp.Terraform`, puis **rouvrir PowerShell**
- [ ] Installer Proxmox dans une VM VMware → [5.1](#51-installer-proxmox-si-vous-nen-avez-pas)
- [ ] Télécharger le template Ubuntu et créer le jeton API → [5.2](#52-préparer-proxmox-une-seule-fois)
- [ ] Créer la clé SSH et enregistrer le jeton sur le PC → [5.3](#53-créer-la-clé-ssh-et-stocker-le-jeton-sur-le-pc)
- [ ] Copier `.env.example` en `.env` et l'adapter → [5.4](#54-configurer-env)

Dans `.env`, remplacer **toutes** les adresses IP par celles de votre réseau et `VOUS` par votre nom d'utilisateur Windows.
Ensuite, suivre la partie C.

### C. Les fois suivantes : mode réel

1. **Démarrer la VM Proxmox** dans VMware et attendre l'invite `pve login:`. Il n'est pas nécessaire de se connecter.
2. **Lancer le projet** dans PowerShell :

   ```powershell
   cd $HOME\marwen
   powershell -ExecutionPolicy Bypass -File .\run_real.ps1 -Port 5050
   ```

   Le script doit afficher **« Proxmox OK »**, puis `Mode PRODUCTION (Proxmox réel)`.

3. **Ouvrir http://localhost:5050** : le badge doit indiquer **« Connecté à Proxmox »**. Sinon, actualiser la page.
4. **Déployer** avec les valeurs du tableau de la partie A. Compter d'une à plusieurs minutes selon la mémoire disponible ;
   **Journal** montre l'avancement.
5. Au statut **En ligne**, cliquer sur le lien : le site s'ouvre, hébergé dans un vrai conteneur Proxmox.

### D. Arrêter le projet

1. **Supprimer** les applications dont vous n'avez plus besoin, pour libérer la mémoire de Proxmox.
2. Appuyer sur **Ctrl + C** dans PowerShell.
3. Éteindre la VM Proxmox : *VM → Power → Shut Down Guest* (pas *Suspend*).

En cas d'erreur, ouvrir le **Journal** de l'application et consulter le [dépannage](#8-dépannage).

> Le projet est accessible depuis les autres appareils du réseau : l'utiliser sur un réseau de confiance,
> ou définir `PAAS_USER` et `PAAS_PASSWORD` dans `.env`.

---

## 1. Deux modes de fonctionnement

| Mode | Besoin | Ce qui se passe |
|---|---|---|
| **Démo** | Python seulement | Tout le cycle (validation, IP/VMID, journal Terraform, statuts, suppression) fonctionne ; seule la création de la machine est **simulée**. Idéal pour essayer ou présenter sans serveur. |
| **Réel** | Un serveur Proxmox VE + Terraform | Terraform crée réellement le conteneur sur Proxmox, l'application est clonée, installée et accessible par son IP. |

Commencez toujours par le **mode démo** pour vérifier que l'installation est correcte.

---

## 2. Prérequis

### Pour le mode démo

| Logiciel | Version | Vérifier | Installer |
|---|---|---|---|
| Python | 3.10 ou plus | `python --version` | https://www.python.org/downloads/ — cocher **« Add python.exe to PATH »** |
| Git | toute version | `git --version` | https://git-scm.com/download/win |

### En plus, pour le mode réel

| Élément | Détail |
|---|---|
| Terraform | 1.5 ou plus — `winget install Hashicorp.Terraform`, puis rouvrir PowerShell et vérifier `terraform version` |
| Proxmox VE | 8 ou 9, sur une machine physique **ou** dans une VM (VMware Workstation / VirtualBox) avec au moins **3 Go de RAM**, 2 vCPU et 32 Go de disque |
| Réseau | Votre PC doit pouvoir joindre l'IP de Proxmox (port 8006) **et** les IP données aux conteneurs (SSH port 22, HTTP port 80) |
| Client SSH | Inclus dans Windows 10/11 (`ssh -V` pour vérifier) |

---

## 3. Récupérer le projet

Ouvrir **PowerShell** puis :

```powershell
cd $HOME
git clone https://github.com/shnefix/marwen.git
cd marwen
```

Si PowerShell refuse d'exécuter les scripts `.ps1` (« l'exécution de scripts est désactivée »), autorisez-les une fois pour votre utilisateur :

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

---

## 4. Lancer en mode démo (5 minutes, sans Proxmox)

Depuis le dossier du projet :

```powershell
.\run_demo.ps1 -Port 5000
```

Au premier lancement, le script crée un environnement Python isolé (`.venv`) et installe Flask. Ensuite :

1. Ouvrir **http://localhost:5000** dans le navigateur.
2. Le badge **« Mode démo (simulation) »** doit être affiché.
3. Faire un déploiement d'essai (voir [section 6](#6-utiliser-linterface)).
4. Pour arrêter : **Ctrl + C** dans PowerShell.

<details>
<summary>Lancement manuel (sans le script)</summary>

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
$env:PAAS_DEMO = "1"
.\.venv\Scripts\python app.py
```
</details>

---

## 5. Lancer en mode réel (avec Proxmox)

### 5.1 Installer Proxmox (si vous n'en avez pas)

1. Télécharger l'ISO **Proxmox VE** : https://www.proxmox.com/en/downloads
2. Créer une VM dans VMware Workstation : 3 Go de RAM minimum, 2 vCPU, disque 32 Go, réseau **NAT**.
3. Installer Proxmox en notant l'**IP** choisie (ex. `192.168.98.60`), la **passerelle** (avec VMware NAT : `x.x.x.2`) et le mot de passe root.
4. Depuis le PC, ouvrir **https://IP-PROXMOX:8006** (accepter l'avertissement de certificat) et se connecter en `root`.

### 5.2 Préparer Proxmox (une seule fois)

Dans l'interface Proxmox : sélectionner le nœud (ex. `pve`) → **Shell**, puis exécuter :

```bash
# 1. Télécharger le template de conteneur Ubuntu
pveam update
pveam available --section system | grep ubuntu      # repérer le nom exact
pveam download local ubuntu-24.04-standard_24.04-2_amd64.tar.zst

# 2. Créer un rôle limité, un utilisateur et un jeton API pour Terraform
pveum role add PaaSDeployer -privs "VM.Allocate VM.Clone VM.Config.CDROM VM.Config.CPU VM.Config.Cloudinit VM.Config.Disk VM.Config.HWType VM.Config.Memory VM.Config.Network VM.Config.Options VM.Audit VM.PowerMgmt Datastore.AllocateSpace Datastore.AllocateTemplate Datastore.Audit SDN.Use Sys.Audit"
pveum user add paas@pve
pveum aclmod / -user paas@pve -role PaaSDeployer
pveum user token add paas@pve terraform --privsep 0
```

La dernière commande affiche une **valeur** de jeton (`value`). **Copiez-la maintenant**, elle n'est plus affichée ensuite.
Le jeton complet a la forme : `paas@pve!terraform=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx`

> Le nom exact du template peut différer selon la version : utilisez celui donné par `pveam available`
> et reportez-le dans `LXC_TEMPLATE` (étape 5.4).

### 5.3 Créer la clé SSH et stocker le jeton (sur le PC)

```powershell
# Clé SSH utilisée par Terraform pour configurer les conteneurs (appuyer sur Entrée à chaque question)
ssh-keygen -t ed25519 -f $HOME\.ssh\paas_ed25519 -N '""'

# Jeton Proxmox : stocké HORS du projet, jamais dans Git
New-Item -ItemType Directory -Force $HOME\.paas | Out-Null
Set-Content -Path $HOME\.paas\proxmox_token -Value 'paas@pve!terraform=COLLER-LA-VALEUR-ICI' -NoNewline
```

### 5.4 Configurer `.env`

```powershell
Copy-Item .env.example .env
notepad .env
```

Adapter les valeurs à **votre** réseau :

| Variable | Exemple | Rôle |
|---|---|---|
| `PAAS_DEMO` | `0` | `0` = mode réel |
| `PROXMOX_ENDPOINT` | `https://192.168.98.60:8006/` | Adresse de l'API Proxmox |
| `PROXMOX_NODE` | `pve` | Nom du nœud (visible à gauche dans l'interface Proxmox) |
| `LXC_TEMPLATE` | `local:vztmpl/ubuntu-24.04-standard_24.04-2_amd64.tar.zst` | Template téléchargé à l'étape 5.2 |
| `DATASTORE` | `local-lvm` | Stockage des disques |
| `BRIDGE` | `vmbr0` | Pont réseau |
| `GATEWAY` / `DNS` | `192.168.98.2` | Passerelle et DNS du réseau Proxmox |
| `IP_POOL_START` / `IP_POOL_END` | `192.168.98.121` / `192.168.98.140` | Plage d'IP **libres** données aux applications (hors DHCP) |
| `VMID_START` | `300` | Premier identifiant utilisé (doit être libre) |
| `PAAS_TOKEN_FILE` | `C:/Users/VOUS/.paas/proxmox_token` | Fichier contenant le jeton |
| `SSH_PUBLIC_KEY_FILE` / `SSH_PRIVATE_KEY_FILE` | `C:/Users/VOUS/.ssh/paas_ed25519.pub` / `...paas_ed25519` | Clé créée à l'étape 5.3 |
| `PAAS_VM_ENABLED` | `0` | `1` seulement si Proxmox dispose de KVM et d'un template VM (voir 5.6) |

> Utilisez des `/` dans les chemins Windows (`C:/Users/...`).

### 5.5 Lancer

1. Vérifier que Proxmox est démarré (l'interface https://IP-PROXMOX:8006 répond).
2. Dans le dossier du projet :

   ```powershell
   .\run_real.ps1 -Port 5000
   ```

   Le script vérifie que Proxmox répond (**« Proxmox OK »**), puis affiche `Mode PRODUCTION (Proxmox réel)`.
3. Ouvrir **http://localhost:5000** : le badge indique **« Connecté à Proxmox »**.
4. Premier déploiement conseillé : le **site statique** de la [section 7](#7-dépôts-de-test-qui-fonctionnent) (~1 min).
   Le conteneur apparaît en direct dans l'interface Proxmox.

**Pour arrêter** : **Ctrl + C** dans PowerShell, puis **éteindre** la VM Proxmox (VMware : *VM → Power → Shut Down Guest*).
Éviter *Suspend* : à la reprise, l'horloge de Proxmox peut être en retard et faire échouer les installations.

### 5.6 (Optionnel) Machines virtuelles

Les conteneurs LXC suffisent pour tous les frameworks. Pour activer aussi l'option **Machine virtuelle** :

- Proxmox doit disposer de **KVM** : si Proxmox tourne dans VMware, activer *Virtualize Intel VT-x/AMD-V*
  dans les réglages du processeur de la VM. Sous Windows, cela nécessite que **Hyper-V / Intégrité de la mémoire**
  soit désactivé. Vérifier dans le Shell Proxmox : `ls /dev/kvm` doit exister.
- Créer un template VM Ubuntu **cloud-init** avec l'ID `9000` et `qemu-guest-agent`.
- Mettre `PAAS_VM_ENABLED=1` dans `.env` et relancer.

Sans KVM, l'option est grisée et l'API refuse proprement les demandes de VM.

---

## 6. Utiliser l'interface

1. **Nom** : minuscules, chiffres et tirets, 3 à 31 caractères (ex. `blog-flask`).
2. **Dépôt GitHub** : URL publique de la forme `https://github.com/utilisateur/projet`.
3. **Branche** et **Framework** correspondant au dépôt.
4. **Type de machine** : *Conteneur LXC*. **Taille** : *Small* conseillée si Proxmox a peu de RAM.
5. **Déployer** → statut *En attente* → *Déploiement…* → *En ligne*, avec le lien vers l'application.
6. **Journal** : sortie Terraform en direct (`init`, `apply`, SSH, installation, déploiement).
7. **Supprimer** : `terraform destroy`, le conteneur est supprimé de Proxmox et l'IP est libérée.

Supprimez les applications après usage pour libérer la RAM de Proxmox.

---

## 7. Dépôts de test qui fonctionnent

Testés en mode réel (conteneur LXC, Ubuntu 24.04) : chacun répond HTTP 200.

| Framework | Dépôt | Branche | Durée approx. |
|---|---|---|---|
| Site statique | `https://github.com/cloudacademy/static-website-example` | `master` | ~1 min |
| Flask | `https://github.com/Azure-Samples/msdocs-python-flask-webapp-quickstart` | `main` | ~2 min |
| Django | `https://github.com/Azure-Samples/msdocs-python-django-webapp-quickstart` | `main` | ~2 min |
| Node.js | `https://github.com/Azure-Samples/nodejs-docs-hello-world` | `main` | ~2 min |
| Laravel | `https://github.com/laravel/laravel` | `13.x` | ~4 min |

Pour tester l'échec : `https://github.com/test/repo-notfound` → statut *Échec*, le journal montre l'erreur git.

**Exigences pour vos propres dépôts** : Flask → `app.py` exposant `app` + `requirements.txt` ;
Django → `manage.py` et un `wsgi.py` ; Node.js → `npm start` qui écoute sur `process.env.PORT` ;
Laravel → projet Laravel standard ; statique → `index.html` à la racine ou dans `public/`.

---

## 8. Dépannage

| Problème | Solution |
|---|---|
| `python` n'est pas reconnu | Réinstaller Python en cochant **Add to PATH**, puis rouvrir PowerShell |
| « l'exécution de scripts est désactivée » | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| Le port 5000 est déjà utilisé | Lancer avec un autre port : `.\run_real.ps1 -Port 5050` puis ouvrir http://localhost:5050 |
| « Proxmox injoignable » | Démarrer Proxmox, attendre ~1 min, vérifier `PROXMOX_ENDPOINT` dans `.env` |
| Le badge indique « Mode démo » alors que vous voulez le réel | `PAAS_DEMO=0` dans `.env` et lancer avec `run_real.ps1` |
| Journal : `401 authentication failure` | Jeton incorrect : vérifier le fichier `PAAS_TOKEN_FILE` (format `paas@pve!terraform=...`) |
| Journal : `403 permission denied` | Droits du rôle insuffisants : refaire `pveum aclmod / -user paas@pve -role PaaSDeployer` |
| Journal : `template ... does not exist` | `LXC_TEMPLATE` ne correspond pas au fichier téléchargé (`pveam list local`) |
| Journal : `timeout - last error: dial tcp ...:22` | Le PC ne joint pas l'IP du conteneur : la plage `IP_POOL_*` doit être dans le même réseau que Proxmox, avec la bonne `GATEWAY` |
| Journal : `VM ... already exists` | `VMID_START` est déjà utilisé sur Proxmox : choisir une autre valeur |
| Statut *Échec* pendant `apt-get` | Le conteneur n'a pas Internet : vérifier `GATEWAY` et `DNS` |
| Journal : `Release file ... is not valid yet`, puis `git: command not found` | L'horloge de Proxmox est en retard (souvent après une mise en veille de la VM). Redémarrer Proxmox, vérifier l'heure avec `date` dans son Shell, puis supprimer l'application en échec et la redéployer |
| L'option *Machine virtuelle* est grisée | Normal sans KVM : voir [5.6](#56-optionnel-machines-virtuelles) |

---

## 9. Structure

```
paas/
├── app.py                     # Backend Flask : API, validation, pool IP, pilotage Terraform
├── templates/index.html       # Interface web
├── static/style.css, app.js   # Style (mobile + mode sombre) et rafraîchissement toutes les 3 s
├── terraform/                 # Template unique : VM (clone cloud-init) ou LXC selon machine_type
│   ├── main.tf  variables.tf  outputs.tf
├── scripts/
│   ├── install_framework.sh   # Nginx + runtime (Python/venv, Node 20, PHP-FPM/Composer)
│   └── deploy_app.sh          # git clone, dépendances, service systemd, conf Nginx
├── deployments/<id>/          # Un répertoire par déploiement (copie du template, tfvars, journal, tfstate)
└── state.json                 # État des déploiements (protégé par un verrou)
```

## 10. API

| Méthode | Route | Rôle |
|---|---|---|
| POST | `/api/deploy` | Crée un déploiement |
| GET | `/api/deployments` | Liste les applications actives |
| GET | `/api/deployments/<id>` | Détail |
| GET | `/api/deployments/<id>/logs` | 200 dernières lignes du journal |
| DELETE | `/api/deployments/<id>` | `terraform destroy` + libération de l'IP |

## 11. Sécurité

- Listes blanches (framework, taille, type) et regex (nom, branche, URL `https://github.com/u/p` uniquement) → pas d'injection dans les scripts.
- Jeton Proxmox via `TF_VAR_proxmox_api_token`, marqué `sensitive`, jamais écrit dans les tfvars.
- HTTP Basic optionnel (`PAAS_USER` / `PAAS_PASSWORD`).
- Applications exécutées sous `appuser` (non privilégié), LXC non privilégiés.
