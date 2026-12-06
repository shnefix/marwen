terraform {
  required_version = ">= 1.5"
  required_providers {
    proxmox = {
      source  = "bpg/proxmox"
      version = "~> 0.66"
    }
    null = {
      source  = "hashicorp/null"
      version = "~> 3.2"
    }
  }
}

provider "proxmox" {
  endpoint  = var.proxmox_endpoint
  # Jeton fourni par l'environnement : TF_VAR_proxmox_api_token ou PROXMOX_VE_API_TOKEN
  api_token = var.proxmox_api_token != "" ? var.proxmox_api_token : null
  insecure  = true
}

locals {
  is_vm  = var.machine_type == "vm"
  ssh_pk = trimspace(file(var.ssh_public_key_file))
  ip     = split("/", var.ip_address)[0]
}

# ---------------------------------------------------------------- VM (KVM)
resource "proxmox_virtual_environment_vm" "app" {
  count     = local.is_vm ? 1 : 0
  name      = var.name
  node_name = var.proxmox_node
  vm_id     = var.vmid
  tags      = ["paas", var.framework]

  clone {
    vm_id = var.vm_template_id
    full  = true
  }

  agent { enabled = true }

  cpu {
    cores = var.cores
    type  = "host"
  }

  memory { dedicated = var.memory }

  disk {
    datastore_id = var.datastore
    interface    = "scsi0"
    size         = var.disk_size
  }

  network_device { bridge = var.bridge }

  initialization {
    ip_config {
      ipv4 {
        address = var.ip_address
        gateway = var.gateway
      }
    }
    dns { servers = [var.dns] }
    user_account {
      username = "root"
      keys     = [local.ssh_pk]
    }
  }
}

# ---------------------------------------------------------------- LXC
resource "proxmox_virtual_environment_container" "app" {
  count        = local.is_vm ? 0 : 1
  node_name    = var.proxmox_node
  vm_id        = var.vmid
  unprivileged = true
  tags         = ["paas", var.framework]

  features { nesting = true }

  cpu { cores = var.cores }
  memory { dedicated = var.memory }

  disk {
    datastore_id = var.datastore
    size         = var.disk_size
  }

  operating_system {
    template_file_id = var.lxc_template
    type             = "ubuntu"
  }

  network_interface {
    name   = "eth0"
    bridge = var.bridge
  }

  initialization {
    hostname = var.name
    ip_config {
      ipv4 {
        address = var.ip_address
        gateway = var.gateway
      }
    }
    dns { servers = [var.dns] }
    user_account { keys = [local.ssh_pk] }
  }
}

# ---------------------------------------------------------------- Provisioning
resource "null_resource" "provision" {
  depends_on = [
    proxmox_virtual_environment_vm.app,
    proxmox_virtual_environment_container.app,
  ]

  connection {
    type        = "ssh"
    host        = local.ip
    user        = "root"
    private_key = file(var.ssh_private_key_file)
    timeout     = "5m"
  }

  provisioner "file" {
    source      = "${var.scripts_dir}/install_framework.sh"
    destination = "/tmp/install_framework.sh"
  }

  provisioner "file" {
    source      = "${var.scripts_dir}/deploy_app.sh"
    destination = "/tmp/deploy_app.sh"
  }

  provisioner "remote-exec" {
    inline = [
      "chmod +x /tmp/install_framework.sh /tmp/deploy_app.sh",
      "/tmp/install_framework.sh '${var.framework}'",
      "/tmp/deploy_app.sh '${var.framework}' '${var.repo_url}' '${var.branch}' '${var.name}'",
    ]
  }
}
