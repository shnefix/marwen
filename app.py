"""
Plateforme PaaS privée — backend Flask.

Pilote Terraform (provider bpg/proxmox) pour créer une VM ou un conteneur LXC,
installer le framework et déployer une application depuis GitHub.

Mode DEMO (PAAS_DEMO=1, par défaut si terraform est absent) : le cycle complet
est simulé (journal Terraform réaliste, statuts, IP) pour une présentation
sans serveur Proxmox.
"""
import ipaddress
import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from datetime import datetime
from functools import wraps
from pathlib import Path

from flask import Flask, Response, jsonify, render_template, request

BASE_DIR = Path(__file__).resolve().parent
TEMPLATE_DIR = BASE_DIR / "terraform"
SCRIPTS_DIR = BASE_DIR / "scripts"
WORK_DIR = BASE_DIR / "deployments"
STATE_FILE = BASE_DIR / "state.json"


def load_env(path: Path) -> None:
    """Charge un fichier .env simple (KEY=VALUE) sans dépendance externe."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


load_env(BASE_DIR / ".env")

# Jeton Proxmox : variable d'environnement, sinon fichier privé hors du projet.
# Il n'est transmis à Terraform que par l'environnement (jamais écrit dans les tfvars).
if not os.getenv("TF_VAR_proxmox_api_token"):
    _token_file = Path(os.getenv("PAAS_TOKEN_FILE", str(Path.home() / ".paas" / "proxmox_token")))
    if _token_file.exists():
        os.environ["TF_VAR_proxmox_api_token"] = _token_file.read_text(encoding="utf-8").strip()

CONFIG = {
    "proxmox_endpoint": os.getenv("PROXMOX_ENDPOINT", "https://192.168.1.10:8006/"),
    "proxmox_node": os.getenv("PROXMOX_NODE", "pve"),
    "vm_template_id": int(os.getenv("VM_TEMPLATE_ID", "9000")),
    "lxc_template": os.getenv("LXC_TEMPLATE", "local:vztmpl/ubuntu-22.04-standard_22.04-1_amd64.tar.zst"),
    "datastore": os.getenv("DATASTORE", "local-lvm"),
    "bridge": os.getenv("BRIDGE", "vmbr0"),
    "gateway": os.getenv("GATEWAY", "192.168.1.1"),
    "dns": os.getenv("DNS", "8.8.8.8"),
    "ip_pool_start": os.getenv("IP_POOL_START", "192.168.1.200"),
    "ip_pool_end": os.getenv("IP_POOL_END", "192.168.1.220"),
    "netmask": os.getenv("NETMASK", "24"),
    "ssh_public_key": os.getenv("SSH_PUBLIC_KEY_FILE", str(Path.home() / ".ssh" / "id_rsa.pub")),
    "ssh_private_key": os.getenv("SSH_PRIVATE_KEY_FILE", str(Path.home() / ".ssh" / "id_rsa")),
    "vmid_start": int(os.getenv("VMID_START", "300")),
}

DEMO = os.getenv("PAAS_DEMO", "1" if shutil.which("terraform") is None else "0") == "1"
# VM : nécessite KVM sur le nœud Proxmox (virtualisation imbriquée) et un template cloud-init.
VM_ENABLED = DEMO or os.getenv("PAAS_VM_ENABLED", "1") == "1"

FRAMEWORKS = {"django", "flask", "nodejs", "laravel", "static"}
MACHINE_TYPES = {"vm", "lxc"}
SIZES = {
    "small": {"cores": 1, "memory": 1024, "disk": 8},
    "medium": {"cores": 2, "memory": 2048, "disk": 16},
    "large": {"cores": 4, "memory": 4096, "disk": 32},
}
NAME_RE = re.compile(r"^[a-z][a-z0-9-]{2,30}$")
BRANCH_RE = re.compile(r"^[A-Za-z0-9._/-]{1,64}$")
REPO_RE = re.compile(r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?(\.git)?/?$")

app = Flask(__name__)
lock = threading.Lock()


# ---------------------------------------------------------------- état JSON
def read_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {}


def write_state(state: dict) -> None:
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(STATE_FILE)


def update(dep_id: str, **fields) -> None:
    with lock:
        state = read_state()
        if dep_id in state:
            state[dep_id].update(fields)
            write_state(state)


# ---------------------------------------------------------------- auth
def requires_auth(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        user, pwd = os.getenv("PAAS_USER"), os.getenv("PAAS_PASSWORD")
        if user and pwd:
            auth = request.authorization
            if not auth or auth.username != user or auth.password != pwd:
                return Response("Authentification requise", 401,
                                {"WWW-Authenticate": 'Basic realm="PaaS"'})
        return f(*args, **kwargs)
    return wrapper


# ---------------------------------------------------------------- IP / VMID
def allocate(state: dict):
    used_ips = {d["ip"] for d in state.values() if d["status"] != "deleted"}
    used_ids = {d["vmid"] for d in state.values() if d["status"] != "deleted"}
    start = ipaddress.IPv4Address(CONFIG["ip_pool_start"])
    end = ipaddress.IPv4Address(CONFIG["ip_pool_end"])
    ip = next((str(ipaddress.IPv4Address(i)) for i in range(int(start), int(end) + 1)
               if str(ipaddress.IPv4Address(i)) not in used_ips), None)
    vmid = CONFIG["vmid_start"]
    while vmid in used_ids:
        vmid += 1
    return ip, vmid


# ---------------------------------------------------------------- validation
def validate(data: dict):
    errors = []
    name = str(data.get("name", "")).strip()
    repo = str(data.get("repo_url", "")).strip()
    branch = str(data.get("branch", "main")).strip() or "main"
    if not NAME_RE.match(name):
        errors.append("Nom invalide (3-31 caractères : minuscules, chiffres, tirets).")
    if data.get("machine_type") not in MACHINE_TYPES:
        errors.append("Type de machine invalide (vm ou lxc).")
    elif data.get("machine_type") == "vm" and not VM_ENABLED:
        errors.append("Machines virtuelles indisponibles sur ce nœud (KVM non disponible) : utilisez un conteneur LXC.")
    if data.get("framework") not in FRAMEWORKS:
        errors.append("Framework inconnu.")
    if data.get("size") not in SIZES:
        errors.append("Taille invalide.")
    if not REPO_RE.match(repo):
        errors.append("Seules les URL https://github.com/utilisateur/projet sont acceptées.")
    if not BRANCH_RE.match(branch) or ".." in branch:
        errors.append("Nom de branche invalide.")
    return errors, {"name": name, "repo_url": repo.rstrip("/"), "branch": branch,
                    "machine_type": data.get("machine_type"),
                    "framework": data.get("framework"), "size": data.get("size")}


# ---------------------------------------------------------------- Terraform
def tfvars_for(dep: dict) -> dict:
    s = SIZES[dep["size"]]
    return {
        "proxmox_endpoint": CONFIG["proxmox_endpoint"],
        "proxmox_node": CONFIG["proxmox_node"],
        "machine_type": dep["machine_type"],
        "name": dep["name"],
        "vmid": dep["vmid"],
        "cores": s["cores"], "memory": s["memory"], "disk_size": s["disk"],
        "vm_template_id": CONFIG["vm_template_id"],
        "lxc_template": CONFIG["lxc_template"],
        "datastore": CONFIG["datastore"], "bridge": CONFIG["bridge"],
        "ip_address": f"{dep['ip']}/{CONFIG['netmask']}",
        "gateway": CONFIG["gateway"], "dns": CONFIG["dns"],
        "ssh_public_key_file": CONFIG["ssh_public_key"],
        "ssh_private_key_file": CONFIG["ssh_private_key"],
        "scripts_dir": str(SCRIPTS_DIR).replace("\\", "/"),
        "framework": dep["framework"], "repo_url": dep["repo_url"],
        "branch": dep["branch"],
    }


def run_cmd(cmd, cwd: Path, log: Path) -> int:
    # Le jeton Proxmox passe uniquement par variable d'environnement (TF_VAR_proxmox_api_token)
    env = os.environ.copy()
    # Sous Windows, os.environ met les noms en majuscules (TF_VAR_PROXMOX_API_TOKEN), que Terraform
    # ne relie pas à var.proxmox_api_token : on passe donc aussi la variable native du provider.
    token = os.environ.get("TF_VAR_proxmox_api_token") or os.environ.get("PROXMOX_VE_API_TOKEN")
    if token:
        env["PROXMOX_VE_API_TOKEN"] = token
    with log.open("a", encoding="utf-8") as fh:
        fh.write(f"\n$ {' '.join(cmd)}\n")
        fh.flush()
        proc = subprocess.Popen(cmd, cwd=cwd, stdout=fh, stderr=subprocess.STDOUT, env=env)
        return proc.wait()


def demo_log(log: Path, dep: dict, destroy=False) -> None:
    kind = "proxmox_virtual_environment_vm" if dep["machine_type"] == "vm" \
        else "proxmox_virtual_environment_container"
    res = f"{kind}.app[0]"
    if destroy:
        lines = [f"$ terraform destroy -auto-approve -no-color",
                 f"{res}: Refreshing state... [id={dep['vmid']}]",
                 f"{res}: Destroying... [id={dep['vmid']}]",
                 f"{res}: Destruction complete after 4s",
                 "Destroy complete! Resources: 2 destroyed."]
    else:
        fw = dep["framework"]
        runtime = {"django": "python3 python3-venv python3-pip", "flask": "python3 python3-venv python3-pip",
                   "nodejs": "nodejs (20.x)", "laravel": "php8.1-fpm composer", "static": "(aucun)"}[fw]
        lines = [
            "$ terraform init -no-color",
            "Initializing provider plugins...",
            "- Installing bpg/proxmox v0.66.1...",
            "Terraform has been successfully initialized!",
            "$ terraform apply -auto-approve -no-color -var-file=deploy.tfvars.json",
            f"{res}: Creating...",
            f"{res}: Still creating... [10s elapsed]",
            f"{res}: Creation complete after {'38s' if dep['machine_type']=='vm' else '9s'} [id={dep['vmid']}]",
            "null_resource.provision: Creating...",
            f"null_resource.provision (remote-exec): Connecting to {dep['ip']} (ssh, user root)...",
            "null_resource.provision (remote-exec): Connected!",
            "null_resource.provision (remote-exec): [install_framework] apt-get update",
            "null_resource.provision (remote-exec): [install_framework] installation de nginx git",
            f"null_resource.provision (remote-exec): [install_framework] runtime : {runtime}",
            f"null_resource.provision (remote-exec): [deploy_app] git clone --branch {dep['branch']} {dep['repo_url']}",
            "null_resource.provision (remote-exec): [deploy_app] installation des dépendances",
            f"null_resource.provision (remote-exec): [deploy_app] service systemd app-{dep['name']} actif",
            "null_resource.provision (remote-exec): [deploy_app] nginx rechargé",
            "null_resource.provision: Creation complete after 1m12s",
            "Apply complete! Resources: 2 added, 0 changed, 0 destroyed.",
            "Outputs:", f'app_url = "http://{dep["ip"]}"',
        ]
    with log.open("a", encoding="utf-8") as fh:
        for line in lines:
            fh.write(line + "\n")
            fh.flush()
            time.sleep(0.7)


def worker_deploy(dep_id: str) -> None:
    dep = read_state()[dep_id]
    wd = WORK_DIR / dep_id
    log = wd / "terraform.log"
    try:
        update(dep_id, status="deploying")
        wd.mkdir(parents=True, exist_ok=True)
        for f in TEMPLATE_DIR.glob("*.tf"):
            shutil.copy(f, wd / f.name)
        (wd / "deploy.tfvars.json").write_text(json.dumps(tfvars_for(dep), indent=2), encoding="utf-8")
        start = time.time()
        if DEMO:
            demo_log(log, dep)
            if "fail" in dep["repo_url"].lower() or "notfound" in dep["repo_url"].lower():
                with log.open("a", encoding="utf-8") as fh:
                    fh.write("Error: remote-exec provisioner error: fatal: repository not found\n")
                raise RuntimeError("Dépôt introuvable")
        else:
            if run_cmd(["terraform", "init", "-no-color"], wd, log) != 0:
                raise RuntimeError("terraform init a échoué")
            if run_cmd(["terraform", "apply", "-auto-approve", "-no-color",
                        "-var-file=deploy.tfvars.json"], wd, log) != 0:
                raise RuntimeError("terraform apply a échoué")
        update(dep_id, status="running", url=f"http://{dep['ip']}",
               duration=round(time.time() - start, 1))
    except Exception as exc:  # noqa: BLE001
        update(dep_id, status="failed", error=str(exc))


def worker_destroy(dep_id: str) -> None:
    dep = read_state()[dep_id]
    wd = WORK_DIR / dep_id
    log = wd / "terraform.log"
    wd.mkdir(parents=True, exist_ok=True)
    try:
        update(dep_id, status="deleting")
        if DEMO:
            demo_log(log, dep, destroy=True)
        elif (wd / "terraform.tfstate").exists():
            if run_cmd(["terraform", "destroy", "-auto-approve", "-no-color",
                        "-var-file=deploy.tfvars.json"], wd, log) != 0:
                raise RuntimeError("terraform destroy a échoué")
        update(dep_id, status="deleted")  # IP et VMID libérés
    except Exception as exc:  # noqa: BLE001
        update(dep_id, status="failed", error=str(exc))


# ---------------------------------------------------------------- routes
@app.get("/")
@requires_auth
def index():
    return render_template("index.html", demo=DEMO, vm_enabled=VM_ENABLED)


@app.post("/api/deploy")
@requires_auth
def deploy():
    errors, clean = validate(request.get_json(silent=True) or {})
    if errors:
        return jsonify({"errors": errors}), 400
    with lock:
        state = read_state()
        if any(d["name"] == clean["name"] and d["status"] != "deleted" for d in state.values()):
            return jsonify({"errors": ["Une application porte déjà ce nom."]}), 409
        ip, vmid = allocate(state)
        if ip is None:
            return jsonify({"errors": ["Plus aucune adresse IP libre dans le pool."]}), 503
        dep_id = uuid.uuid4().hex[:8]
        state[dep_id] = {**clean, "id": dep_id, "ip": ip, "vmid": vmid, "status": "pending",
                         "url": None, "error": None, "duration": None,
                         "created_at": datetime.now().isoformat(timespec="seconds")}
        write_state(state)
    threading.Thread(target=worker_deploy, args=(dep_id,), daemon=True).start()
    return jsonify(state[dep_id]), 202


@app.get("/api/deployments")
@requires_auth
def list_deployments():
    deps = [d for d in read_state().values() if d["status"] != "deleted"]
    return jsonify(sorted(deps, key=lambda d: d["created_at"], reverse=True))


@app.get("/api/deployments/<dep_id>")
@requires_auth
def get_deployment(dep_id):
    dep = read_state().get(dep_id)
    return (jsonify(dep), 200) if dep else (jsonify({"error": "introuvable"}), 404)


@app.get("/api/deployments/<dep_id>/logs")
@requires_auth
def get_logs(dep_id):
    if not re.fullmatch(r"[0-9a-f]{8}", dep_id):
        return jsonify({"error": "id invalide"}), 400
    log = WORK_DIR / dep_id / "terraform.log"
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()[-200:] if log.exists() else []
    return jsonify({"lines": lines})


@app.delete("/api/deployments/<dep_id>")
@requires_auth
def delete_deployment(dep_id):
    dep = read_state().get(dep_id)
    if not dep or dep["status"] == "deleted":
        return jsonify({"error": "introuvable"}), 404
    if dep["status"] in ("pending", "deploying", "deleting"):
        return jsonify({"error": "opération en cours, réessayez plus tard"}), 409
    threading.Thread(target=worker_destroy, args=(dep_id,), daemon=True).start()
    return jsonify({"status": "deleting"}), 202


if __name__ == "__main__":
    WORK_DIR.mkdir(exist_ok=True)
    print(f" * Mode {'DEMO (simulation)' if DEMO else 'PRODUCTION (Proxmox réel)'}")
    if not DEMO and not os.getenv("TF_VAR_proxmox_api_token"):
        print(" ! ATTENTION : jeton Proxmox absent (TF_VAR_proxmox_api_token ou ~/.paas/proxmox_token)")
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
