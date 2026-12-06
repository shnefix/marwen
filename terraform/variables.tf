variable "proxmox_endpoint" { type = string }
variable "proxmox_api_token" {
  type      = string
  sensitive = true
  default   = "" # jamais écrit dans le fichier de variables
}
variable "proxmox_node" { type = string }

variable "machine_type" {
  type = string
  validation {
    condition     = contains(["vm", "lxc"], var.machine_type)
    error_message = "machine_type doit être vm ou lxc."
  }
}

variable "name" { type = string }
variable "vmid" { type = number }
variable "cores" { type = number }
variable "memory" { type = number }
variable "disk_size" { type = number }

variable "vm_template_id" { type = number }
variable "lxc_template" { type = string }
variable "datastore" { type = string }
variable "bridge" { type = string }

variable "ip_address" { type = string } # ex. 192.168.1.200/24
variable "gateway" { type = string }
variable "dns" { type = string }

variable "ssh_public_key_file" { type = string }
variable "ssh_private_key_file" { type = string }
variable "scripts_dir" { type = string }

variable "framework" {
  type = string
  validation {
    condition     = contains(["django", "flask", "nodejs", "laravel", "static"], var.framework)
    error_message = "Framework non supporté."
  }
}
variable "repo_url" { type = string }
variable "branch" { type = string }
