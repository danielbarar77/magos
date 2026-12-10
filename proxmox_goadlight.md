# Proxmox on a Laptop + GOAD-Light + WireGuard VPS Gateway — Build Guide

## Overview

This guide turns a laptop into a single-node Proxmox VE 9.2 host. The host runs GOAD-Light, which is 3 Windows Server 2019 VMs across 2 AD domains, on an isolated NAT'd lab network. You reach it from anywhere through a small rented VPS that runs WireGuard.

**How this differs from the official GOAD-on-Proxmox guide.** Mayfly's guide targets a rented server with a public IP, a pfSense router VM and OpenVPN. On a laptop behind home NAT or CGNAT, this guide makes three changes:

- The Proxmox host itself routes and NATs the lab VLAN and serves DNS/DHCP with dnsmasq. That replaces pfSense and saves 2–4 GB of RAM.
- A WireGuard hub on a VPS replaces OpenVPN. Every peer connects outbound to the VPS, and the VPS relays packets between VPN users and the lab only.
- Everything GOAD expects stays the same: bridge `vmbr3`, VLAN 10, gateway/DNS at `.1`, storage `local`. The GOAD scripts then work unmodified.

```
  VPN users                        VPS hub (public IPv4)            Proxmox laptop (home NAT/CGNAT)
  wg0 10.99.0.10, .11, .20 … ─WG─▶ wg0 10.99.0.1            ◀──WG── wg0 10.99.0.2
  (dial out)                       UDP 51820                        (dials out, keepalive 25 s)
                                   relays users <-> lab/Proxmox      │            ╳ home LAN 192.168.1.0/24
                                   only; no user<->user,             │ routed,       (router, NAS, PCs)
                                   no internet                       │ no NAT        never reachable
                                                                     ▼               from the VPN or the lab
                                                      vmbr3.10 192.168.10.1
                                                      gateway · DNS · DHCP · NAT to internet
                                                                     │ VLAN 10
                       ┌─────────────────────┬───────────────────────┼─────────────────────┐
                  DC01 .10              DC02 .11               SRV02 .22          provisioning .2
                kingslanding           winterfell             castelblack            (LXC 900)
```

### Who can reach what

| From                   | Can reach                                                                                                                     | Cannot reach                                                                                |
| ---------------------- | ----------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| VPN user               | AD lab `192.168.10.0/24`, Proxmox web UI (`10.99.0.2:8006` / `192.168.10.1:8006`); SSH to the host only from your own devices | Home router and home LAN `192.168.1.0/24`, the internet through the tunnel, other VPN users |
| Lab VMs                | Each other, VPN users (replies and callbacks), the internet through NAT                                                       | Home LAN, the Proxmox host (except DHCP/DNS/ping), any other private range                  |
| Provisioning container | Lab VMs, Proxmox API, internet                                                                                                | Home LAN                                                                                    |

These rules are enforced in two places: on the VPS hub and again on the Proxmox host, which is the only machine that sits on your home LAN. Even a VPN user who edits their own WireGuard config can't get past them (Part 4.5 explains why).

### Address plan

| Item                         | Value                                      | Notes                                                                |
| ---------------------------- | ------------------------------------------ | -------------------------------------------------------------------- |
| Proxmox management (`vmbr0`) | e.g. `192.168.1.50/24` on your home LAN    | Static IP; reserve it in your router too. Not reachable from the VPN |
| Lab bridge                   | `vmbr3`, VLAN-aware, no physical port      | Name hard-coded in GOAD's Packer file                                |
| Lab subnet                   | `192.168.10.0/24`, VLAN 10                 | GOAD `ip_range = 192.168.10`                                         |
| Gateway + DNS + DHCP         | `192.168.10.1` (host interface `vmbr3.10`) | GOAD sets VM DNS to `.1` during provisioning                         |
| Provisioning container       | `192.168.10.2`                             | Runs Packer, Terraform, Ansible                                      |
| DC01 kingslanding            | `192.168.10.10`                            | sevenkingdoms.local DC                                               |
| DC02 winterfell              | `192.168.10.11`                            | north.sevenkingdoms.local DC                                         |
| SRV02 castelblack            | `192.168.10.22`                            | IIS, MSSQL, SMB share                                                |
| DHCP pool                    | `192.168.10.100–200`                       | Packer builds                                                        |
| WireGuard hub / Proxmox      | `10.99.0.1` / `10.99.0.2`                  | Tunnel endpoints                                                     |
| Your own VPN devices         | `10.99.0.10–19`                            | Lab + Proxmox UI + host SSH                                          |
| Other VPN users              | `10.99.0.20–99`                            | Lab + Proxmox UI (own account), no host SSH                          |
| VPS hub endpoint             | `VPS_IP:51820/udp`                         | The only listening port in the whole design                          |

### Hardware

| Resource | Minimum                                                      | Recommended                                    | Why                                                                                                                                                |
| -------- | ------------------------------------------------------------ | ---------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| RAM      | 16 GB (tight)                                                | 32 GB                                          | The 3 lab VMs ask for about 12.1 GiB (3,096 + 3,096 + 6,240 MB). Add about 2 GB for the host, 2 GB for the container and 4 GB while Packer builds. |
| CPU      | 4 cores, VT-x/AMD-V                                          | 6+ cores / 12 threads                          | Each lab VM gets 2 vCPUs (`cpu type host`)                                                                                                         |
| Disk     | 256 GB SSD                                                   | 500 GB+ NVMe                                   | 40 GB template, growing linked clones, about 6 GB of ISOs, snapshots. **The disk is wiped.**                                                       |
| Network  | Ethernet                                                     | Built-in RJ45 or a USB 3/USB-C gigabit adapter | Proxmox bridges need wired Ethernet; Wi-Fi is not supported for bridging                                                                           |
| VPS      | 1 vCPU, 512 MB–1 GB RAM, public IPv4, **KVM** virtualization | EU region close to Romania                     | Needs a kernel with WireGuard; avoid OpenVZ/LXC-based VPS plans                                                                                    |

**Time:** about 3–5 hours end to end, mostly unattended. The Packer template takes about 30–60 min and the Ansible provisioning about 1–2 h on laptop hardware.

> GOAD is deliberately vulnerable. Never bridge the lab VMs onto your home LAN. The design below keeps them behind NAT, blocks them from your home network and the hypervisor, and only exposes them to your WireGuard peers.

## Part 1 — Prepare the laptop and install Proxmox VE 9.2

At the end of this part you will have Proxmox running and its web UI open at `https://<laptop-ip>:8006`.

### 1.1 Firmware (BIOS/UEFI) settings

1. Enable **Intel VT-x** or **AMD-V/SVM**. This is required; Windows VMs will not start without it.
2. Optionally enable **VT-d / AMD-Vi (IOMMU)**. It is only needed for PCI passthrough.
3. Disable **Fast Boot** so the laptop can boot from USB. Secure Boot can stay on, because Proxmox ships signed boot components.
4. If the firmware has **Power on when AC is connected** or **AC recovery**, enable it so the laptop restarts after a power cut.

### 1.2 Create the installer USB

1. Download **Proxmox VE 9.2 ISO Installer (9.2-1)** from [proxmox.com/downloads](https://www.proxmox.com/en/downloads).
2. Verify the checksum. On Linux/macOS run `sha256sum proxmox-ve_9.2-1.iso`; on Windows run `certutil -hashfile proxmox-ve_9.2-1.iso SHA256`. Compare the result with the SHA256 on the download page.
3. Write the ISO to a USB stick of 2 GB or more with **balenaEtcher**. Rufus also works, but choose **DD image mode** when it asks. On Linux you can use `sudo dd if=proxmox-ve_9.2-1.iso of=/dev/sdX bs=4M status=progress conv=fsync`.

### 1.3 Install

Plug in Ethernet before you boot the installer, so the installer detects the NIC and builds `vmbr0` on it.

1. Boot from the USB (usually F12, F9 or Esc for the boot menu) and choose **Install Proxmox VE (Graphical)**.
2. **Target disk:** select the internal SSD. Open **Options** and keep **ext4**. Leave the advanced sizes at their defaults; Part 2 gives all the space to `local`.
3. **Location:** Country `Romania`, Time zone `Europe/Bucharest`, plus your keyboard layout.
4. **Password and email:** set a strong root password. Any valid email works.
5. **Management network:**
   - Interface: your Ethernet NIC. A USB adapter shows up as `enx…`.
   - Hostname (FQDN): `goad.home.arpa`. The first label, `goad`, becomes the **node name** used later in Packer and GOAD config.
   - IP: a free static address outside your router's DHCP pool, e.g. `192.168.1.50/24`.
   - Gateway: your router, e.g. `192.168.1.1`. DNS: your router or `1.1.1.1`.
6. Click **Install**. Remove the USB when it reboots.
7. From another computer on the same LAN, open `https://192.168.1.50:8006`. Accept the self-signed certificate and log in as `root` with realm **Linux PAM**. Dismiss the "No valid subscription" popup.

> Don't rename the host later. Proxmox ties the node name to the hostname, and GOAD's config files reference it.

## Part 2 — Post-install configuration

This part does three things: switches to the free update repo, gives the whole disk to the `local` storage that GOAD expects, and stops the laptop sleeping when the lid closes. Run the commands in the host shell (**goad → Shell** in the web UI, or `ssh root@192.168.1.50`).

### 2.1 Use the no-subscription repository

In the web UI go to **goad → Updates → Repositories**:

1. Select each `enterprise.proxmox.com` entry (PVE and Ceph) and click **Disable**.
2. Click **Add**, choose **No-Subscription**, then click **Add**.

Then update and reboot:

```bash
apt update && apt full-upgrade -y
reboot
```

### 2.2 Merge `local-lvm` into `local`

GOAD's Packer config builds **qcow2** disks, and GOAD's `pm_storage` defaults to `local`. A directory storage supports qcow2, snapshots and linked clones. The installer, though, gives `local` only about a quarter of the disk. On a fresh install with no VMs yet, reclaim the rest:

```bash
pvesm remove local-lvm
lvremove -y /dev/pve/data
lvresize -l +100%FREE /dev/pve/root
resize2fs /dev/mapper/pve-root
pvesm set local --content iso,vztmpl,backup,images,rootdir,snippets
df -h /    # root should now be almost the whole disk
```

### 2.3 Laptop-specific tweaks

To keep the laptop running with the lid closed and never let it sleep:

```bash
mkdir -p /etc/systemd/logind.conf.d
cat > /etc/systemd/logind.conf.d/lid.conf <<'EOF'
[Login]
HandleLidSwitch=ignore
HandleLidSwitchExternalPower=ignore
HandleLidSwitchDocked=ignore
EOF
systemctl restart systemd-logind
systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
```

To turn the screen off after 60 s, which saves power and the panel:

```bash
sed -i 's/^GRUB_CMDLINE_LINUX_DEFAULT="quiet"/GRUB_CMDLINE_LINUX_DEFAULT="quiet consoleblank=60"/' /etc/default/grub
update-grub
```

(If `proxmox-boot-tool status` says the host boots with systemd-boot, add `consoleblank=60` to `/etc/kernel/cmdline` instead and run `proxmox-boot-tool refresh`.)

A few more tips:

- Keep it on AC. The battery then acts as a small UPS. If the firmware offers a charge limit of 60–80%, turn it on, because the laptop will sit plugged in 24/7.
- Give it airflow. Three Windows VMs keep the CPU busy during provisioning, so don't run it closed on a soft surface.
- KSM (memory page sharing) is on by default in Proxmox. It helps a lot with 3 near-identical Windows VMs.

If you're short on RAM, check `free -h` before and after the lab is up.

## Part 3 — Build the lab network and the firewall

The lab lives on VLAN 10 of an internal bridge, `vmbr3`, that has no physical port. The host is the lab's gateway at `192.168.10.1`. It NATs lab traffic out to the internet and routes traffic between the lab and the WireGuard tunnel without NAT. It also runs dnsmasq for DNS and DHCP. The firewall keeps both the lab and the VPN users away from your home LAN.

### 3.1 Enable IP forwarding

```bash
cat > /etc/sysctl.d/99-goad.conf <<'EOF'
net.ipv4.ip_forward = 1
EOF
sysctl --system
```

Only IPv4 forwarding is needed. The lab isn't IPv6-routed. Turning on IPv6 forwarding would also make the host ignore router advertisements on `vmbr0`, which can break its own IPv6.

### 3.2 Firewall script: NAT, lab isolation, VPN isolation

All of the host's rules live in one idempotent script. It flushes and rebuilds its own chains, so you can safely re-run it after any edit. Rules that mention `wg0` work even before the tunnel exists (Part 4).

```bash
cat > /usr/local/sbin/goad-nat.sh <<'EOF'
#!/bin/sh
# Firewall for the GOAD lab host
LAB=192.168.10.0/24      # AD lab, VLAN 10
LABIF=vmbr3.10
WAN=vmbr0                # home LAN / internet uplink
WG=10.99.0.0/24          # WireGuard peers (Part 4)
WGIF=wg0
PROV=192.168.10.2        # provisioning container (Part 6)
OWNER=10.99.0.10-10.99.0.19   # your own VPN devices: allowed to SSH into the host

# 1. Masquerade lab traffic to the internet. Only via vmbr0; tunnel traffic is routed, never NATed.
iptables -t nat -C POSTROUTING -s $LAB -o $WAN -j MASQUERADE 2>/dev/null || \
  iptables -t nat -A POSTROUTING -s $LAB -o $WAN -j MASQUERADE

# 2. LAB -> forwarded: the lab itself and VPN peers are allowed, every private range is blocked
iptables -N GOAD-ISO 2>/dev/null; iptables -F GOAD-ISO
iptables -A GOAD-ISO -d $LAB -j RETURN
iptables -A GOAD-ISO -d $WG  -j RETURN
iptables -A GOAD-ISO -d 10.0.0.0/8      -j DROP
iptables -A GOAD-ISO -d 172.16.0.0/12   -j DROP
iptables -A GOAD-ISO -d 192.168.0.0/16  -j DROP   # includes your home LAN
iptables -A GOAD-ISO -d 100.64.0.0/10   -j DROP   # ISP CGNAT space (router WAN side)
iptables -A GOAD-ISO -d 169.254.0.0/16  -j DROP
iptables -C FORWARD -s $LAB -j GOAD-ISO 2>/dev/null || \
  iptables -I FORWARD -s $LAB -j GOAD-ISO

# 3. LAB -> the host itself: DHCP, DNS, ping, and the API for the provisioning container only
iptables -N GOAD-IN 2>/dev/null; iptables -F GOAD-IN
iptables -A GOAD-IN -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
iptables -A GOAD-IN -p udp --dport 67 -j ACCEPT
iptables -A GOAD-IN -p udp --dport 53 -j ACCEPT
iptables -A GOAD-IN -p tcp --dport 53 -j ACCEPT
iptables -A GOAD-IN -p icmp -j ACCEPT
iptables -A GOAD-IN -s $PROV -p tcp --dport 8006 -j ACCEPT
iptables -A GOAD-IN -j DROP
iptables -C INPUT -i $LABIF -j GOAD-IN 2>/dev/null || \
  iptables -I INPUT -i $LABIF -j GOAD-IN

# 4. VPN -> forwarded: the AD lab only. Never the home LAN, never the internet.
iptables -N GOAD-VPN 2>/dev/null; iptables -F GOAD-VPN
iptables -A GOAD-VPN -d $LAB -j RETURN
iptables -A GOAD-VPN -j DROP
iptables -C FORWARD -i $WGIF -j GOAD-VPN 2>/dev/null || \
  iptables -I FORWARD -i $WGIF -j GOAD-VPN

# 5. VPN -> the host itself: Proxmox web UI for every VPN user, SSH only from your own devices
iptables -N GOAD-VPN-IN 2>/dev/null; iptables -F GOAD-VPN-IN
iptables -A GOAD-VPN-IN -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
iptables -A GOAD-VPN-IN -p icmp -j ACCEPT
iptables -A GOAD-VPN-IN -p tcp --dport 8006 -j ACCEPT
iptables -A GOAD-VPN-IN -p tcp --dport 22 -m iprange --src-range $OWNER -j ACCEPT
iptables -A GOAD-VPN-IN -j DROP
iptables -C INPUT -i $WGIF -j GOAD-VPN-IN 2>/dev/null || \
  iptables -I INPUT -i $WGIF -j GOAD-VPN-IN
EOF
chmod +x /usr/local/sbin/goad-nat.sh
```

What each chain protects:

- **Chain 2 (`GOAD-ISO`)** stops a compromised lab VM from reaching your router or home devices. If you're behind CGNAT, the router's WAN address is in `100.64.0.0/10`, so that's blocked too. That matters because a VPN user who takes over a lab VM could otherwise use it as a stepping stone.
- **Chain 3 (`GOAD-IN`)** is needed because traffic from a lab VM to `192.168.1.50` or `10.99.0.2` is addressed to the host itself. It goes through `INPUT`, not `FORWARD`, so chain 2 alone would leave the hypervisor's SSH and web UI open to the lab. Because it allows the API by source IP, keep the `infra_as_code` password strong (Part 5.1).
- **Chain 4 (`GOAD-VPN`)** is what keeps VPN users off your home network. Anything arriving from the tunnel that isn't addressed to `192.168.10.0/24` is dropped, including the router at `192.168.1.1`, other home devices and the internet. Replies to lab callbacks are addressed to the lab, so they pass.
- **Chain 5 (`GOAD-VPN-IN`)** gives VPN users the Proxmox web UI but no other host services. SSH (a root shell on a machine that sits on your home LAN) is allowed only from your own address range.

### 3.3 Add the bridge and the gateway interface

Append this to `/etc/network/interfaces`. Keep the existing `lo`, NIC and `vmbr0` stanzas untouched.

```
auto vmbr3
iface vmbr3 inet manual
        bridge-ports none
        bridge-stp off
        bridge-fd 0
        bridge-vlan-aware yes
        bridge-vids 2-4094
#GOAD lab bridge (VLAN-aware, no uplink)

auto vmbr3.10
iface vmbr3.10 inet static
        address 192.168.10.1/24
        post-up /usr/local/sbin/goad-nat.sh
#GOAD lab gateway - VLAN 10
```

Apply and check:

```bash
ifreload -a
ip -br addr show vmbr3.10          # 192.168.10.1/24 (NO-CARRIER until a VM attaches is normal)
iptables -t nat -S POSTROUTING | grep 192.168.10
iptables -S GOAD-ISO; iptables -S GOAD-IN; iptables -S GOAD-VPN; iptables -S GOAD-VPN-IN
```

The bridge and VLAN interface now also show in **goad → System → Network**. Because the script runs as the `post-up` hook of `vmbr3.10`, the rules come back after every reboot.

> Leave the Proxmox **Datacenter → Firewall** disabled. These raw iptables rules assume the default `ACCEPT` policy on `FORWARD`. If you enable the Proxmox firewall later, you have to recreate the same allowances there.

### 3.4 DNS + DHCP with dnsmasq

Packer's Windows build gets its IP from DHCP, and GOAD points the VMs' DNS at `.1` until the DCs exist.

```bash
apt install -y dnsmasq
cat > /etc/dnsmasq.d/goad.conf <<'EOF'
# Serve DNS/DHCP only on the GOAD lab VLAN
interface=vmbr3.10
bind-dynamic
domain-needed
bogus-priv
dhcp-range=192.168.10.100,192.168.10.200,255.255.255.0,12h
dhcp-option=option:router,192.168.10.1
dhcp-option=option:dns-server,192.168.10.1
EOF
systemctl enable dnsmasq
systemctl restart dnsmasq
systemctl status dnsmasq --no-pager
```

dnsmasq forwards queries to the upstream resolvers in the host's `/etc/resolv.conf`, i.e. your router. `interface=` keeps it off your home LAN and off the tunnel. The lab VMs only use it until GOAD switches them to the DCs.

## Part 4 — WireGuard gateway on a VPS

A small VPS with a public IPv4 address acts as the hub. The Proxmox laptop and each VPN user's device are spokes that connect outbound to it. The hub relays packets between VPN users and the Proxmox side only. It never relays between two VPN users, and never out to the internet. Do this part now so you can finish the rest remotely.

| Node            | WireGuard IP    | Routes it carries                                        |
| --------------- | --------------- | -------------------------------------------------------- |
| VPS hub         | `10.99.0.1`     | Listens on UDP `51820`; relay policy in 4.3              |
| Proxmox laptop  | `10.99.0.2`     | `192.168.10.0/24` (the lab) only, never `192.168.1.0/24` |
| Your devices    | `10.99.0.10–19` | —                                                        |
| Other VPN users | `10.99.0.20–99` | —                                                        |

### 4.1 Rent the VPS

1. Pick a KVM-based plan with a public IPv4 address. The smallest plan is plenty, e.g. Vultr's $5 1 GB plan, or a Kamatera trial. Hourly billing is convenient if the lab is temporary.
2. Image: **Ubuntu 24.04**. Region: an EU location close to Romania (Bucharest, Frankfurt, Amsterdam or Vienna), so RDP stays responsive. Add your SSH public key.
3. If the provider has a cloud firewall, allow **UDP 51820** and **TCP 22** inbound, and nothing else.
4. Note the VPS public IPv4 address. It's `VPS_IP` below.

### 4.2 Generate keys on both ends

**On the VPS** (as root):

```bash
apt update && apt full-upgrade -y
apt install -y wireguard iptables qrencode
echo 'net.ipv4.ip_forward = 1' > /etc/sysctl.d/99-wg.conf
sysctl --system
umask 077
wg genkey | tee /etc/wireguard/hub.key | wg pubkey > /etc/wireguard/hub.pub
cat /etc/wireguard/hub.pub      # = VPS_PUBLIC_KEY
```

**On the Proxmox host:**

```bash
apt install -y wireguard
umask 077
wg genkey | tee /etc/wireguard/pve.key | wg pubkey > /etc/wireguard/pve.pub
cat /etc/wireguard/pve.pub      # = PROXMOX_PUBLIC_KEY
```

Keep both public keys at hand. Private keys never leave their machine.

### 4.3 Configure the VPS hub

First the relay policy. It allows exactly two kinds of traffic: VPN user ↔ lab, and VPN user ↔ Proxmox host. Everything else is dropped, including user ↔ user traffic, tunnel → internet and internet → tunnel.

```bash
cat > /etc/wireguard/hub-fw.sh <<'EOF'
#!/bin/sh
# Hub relay policy: VPN users <-> lab / Proxmox only
LAB=192.168.10.0/24
PVE=10.99.0.2
iptables -D FORWARD -i wg0 -j WG-RELAY 2>/dev/null
iptables -D FORWARD -o wg0 -j WG-RELAY 2>/dev/null
iptables -F WG-RELAY 2>/dev/null; iptables -X WG-RELAY 2>/dev/null
[ "$1" = down ] && exit 0
iptables -N WG-RELAY
iptables -A WG-RELAY ! -i wg0 -j DROP      # internet -> tunnel
iptables -A WG-RELAY ! -o wg0 -j DROP      # tunnel -> internet (no exit node)
iptables -A WG-RELAY -d $LAB -j ACCEPT     # user -> lab
iptables -A WG-RELAY -s $LAB -j ACCEPT     # lab -> user (replies, callbacks)
iptables -A WG-RELAY -d $PVE -j ACCEPT     # user -> Proxmox host
iptables -A WG-RELAY -s $PVE -j ACCEPT     # Proxmox host -> user (replies)
iptables -A WG-RELAY -j DROP               # user <-> user, anything else
iptables -I FORWARD 1 -i wg0 -j WG-RELAY
iptables -I FORWARD 1 -o wg0 -j WG-RELAY
EOF
chmod 700 /etc/wireguard/hub-fw.sh
```

Then the hub config. Replace `PROXMOX_PUBLIC_KEY` with the real key from 4.2:

```bash
cat > /etc/wireguard/wg0.conf <<EOF
[Interface]
Address    = 10.99.0.1/24
ListenPort = 51820
MTU        = 1380
PrivateKey = $(cat /etc/wireguard/hub.key)
PostUp     = /etc/wireguard/hub-fw.sh up
PostDown   = /etc/wireguard/hub-fw.sh down

# Proxmox laptop (lab gateway). The lab range only - never add 192.168.1.0/24 here.
[Peer]
PublicKey  = PROXMOX_PUBLIC_KEY
AllowedIPs = 10.99.0.2/32, 192.168.10.0/24
EOF
chmod 600 /etc/wireguard/wg0.conf
```

`AllowedIPs` on the Proxmox peer does two jobs. It tells the hub to send lab-bound traffic to the laptop, and `wg-quick` installs the matching `192.168.10.0/24` route on the VPS automatically. The hub has no route to your home LAN at all.

If `ufw status` says **active** on this image, open the port. The relay chain sits in front of ufw's own forwarding rules.

```bash
ufw allow 22/tcp && ufw allow 51820/udp
```

Lock down SSH: in `/etc/ssh/sshd_config` set `PasswordAuthentication no`. If you'll have other VPN users, also add `ListenAddress VPS_IP`, so SSH isn't offered on the tunnel address `10.99.0.1`. Then run `systemctl restart ssh` and start the hub:

```bash
systemctl enable --now wg-quick@wg0
wg show
iptables -S WG-RELAY
```

### 4.4 Configure the Proxmox laptop as a peer

On the Proxmox host, replace `VPS_PUBLIC_KEY` and `VPS_IP`, then run:

```bash
cat > /etc/wireguard/wg0.conf <<EOF
[Interface]
Address    = 10.99.0.2/24
MTU        = 1380
PrivateKey = $(cat /etc/wireguard/pve.key)
# Clamp TCP MSS for lab <-> tunnel traffic so large RDP/SMB/LDAP transfers don't stall
PostUp     = iptables -t mangle -A FORWARD -o %i -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu
PostDown   = iptables -t mangle -D FORWARD -o %i -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu

[Peer]
# VPS hub
PublicKey           = VPS_PUBLIC_KEY
Endpoint            = VPS_IP:51820
AllowedIPs          = 10.99.0.0/24
PersistentKeepalive = 25
EOF
chmod 600 /etc/wireguard/wg0.conf
systemctl enable --now wg-quick@wg0
```

How this works:

- `PersistentKeepalive = 25` keeps the outbound NAT mapping open through home NAT or CGNAT, so the hub can always reach the laptop.
- `AllowedIPs = 10.99.0.0/24` means the host accepts only packets with a tunnel source address from the hub, and routes the lab's replies back into the tunnel.
- `MTU = 1380` leaves headroom for PPPoE and mobile links. Use the same value on every peer.

Check the handshake **on the VPS**:

```bash
wg show        # "latest handshake" for the Proxmox peer appears within ~25 s
ping -c3 10.99.0.2
ping -c3 192.168.10.1
```

### 4.5 Why VPN users can't reach your home network

Three independent layers stop a VPN user, even one who edits their own config to add `192.168.1.0/24`:

1. **WireGuard cryptokey routing.** The hub accepts packets from a user only if the source address is that user's own `/32`. A user therefore can't pretend to be the lab or the Proxmox host to slip past the relay rules.
2. **The hub.** It has no route to `192.168.1.0/24`, and `WG-RELAY` only relays to `192.168.10.0/24` and `10.99.0.2`. Anything else would leave through the VPS's internet interface, and `! -o wg0 → DROP` stops it.
3. **The Proxmox host.** `GOAD-VPN` drops anything from `wg0` that isn't addressed to the lab, and `GOAD-VPN-IN` only exposes the web UI (plus SSH for your own range). A user who compromises a lab VM is still behind `GOAD-ISO`, which blocks the home LAN and the router's WAN side.

The one way in that remains is **through the Proxmox host itself**. Anyone with a root shell on the host, or with root in the web UI (which has a Shell button), is on your home LAN. So:

- **Don't share `root@pam`.** Give every other VPN user their own Proxmox account, limited to the lab VMs:

```bash
pveum user add alice@pve --comment "VPN user"
pveum passwd alice@pve
pveum acl modify /pool/GOAD --users alice@pve --roles PVEVMUser   # console + power for lab VMs only
```

`PVEVMUser` gives console, power and status for the VMs in pool **GOAD**. It doesn't give a node shell, storage, network settings or the templates. Users log in to the web UI with realm **Proxmox VE authentication server**.

- **Keep other users outside `10.99.0.10–19`.** Only that range can SSH into the host (chain 5).

### 4.6 Add VPN users and devices

Every client uses the same peer block. Only the client's own `Address` and key differ. Pick the address from the right range: `.10–.19` for your own devices, `.20–.99` for anyone else.

**Windows / macOS (WireGuard app):**

1. Install it from [wireguard.com/install](https://www.wireguard.com/install/).
2. Choose **Add Tunnel → Add empty tunnel**. The app generates a key pair; copy the **public key** it shows.
3. Paste in the rest so the config looks like this:

```ini
[Interface]
PrivateKey = (generated by the app)
Address    = 10.99.0.10/32
MTU        = 1380

[Peer]
PublicKey           = VPS_PUBLIC_KEY
Endpoint            = VPS_IP:51820
AllowedIPs          = 10.99.0.2/32, 192.168.10.0/24
PersistentKeepalive = 25
```

`AllowedIPs` contains only the Proxmox host and the lab. That's all a user can reach anyway, and the rest of their traffic, including their own internet, stays off the tunnel.

**Linux:** generate a key with `wg genkey | tee client.key | wg pubkey > client.pub` and put the same config in `/etc/wireguard/wg0.conf`. If the client uses systemd-resolved, add these two lines to `[Interface]` to get split DNS for the lab automatically. They only work once Part 8 is done.

```ini
PostUp   = resolvectl dns %i 192.168.10.10; resolvectl domain %i ~sevenkingdoms.local
PostDown = resolvectl revert %i
```

Then run `sudo wg-quick up wg0`.

**Phone:** generate the config on the VPS and scan it from the WireGuard app:

```bash
cd /etc/wireguard && umask 077
wg genkey | tee phone.key | wg pubkey > phone.pub
cat > phone.conf <<EOF
[Interface]
PrivateKey = $(cat phone.key)
Address    = 10.99.0.11/32
MTU        = 1380

[Peer]
PublicKey           = $(cat hub.pub)
Endpoint            = VPS_IP:51820
AllowedIPs          = 10.99.0.2/32, 192.168.10.0/24
PersistentKeepalive = 25
EOF
qrencode -t ansiutf8 < phone.conf
cat phone.pub     # register this key on the hub (next step)
```

After scanning, delete `phone.key` and `phone.conf` from the VPS.

**Register each client on the VPS.** Append a peer to the VPS `/etc/wireguard/wg0.conf`, then reload without dropping existing tunnels:

```ini
# laptop
[Peer]
PublicKey  = CLIENT_PUBLIC_KEY
AllowedIPs = 10.99.0.10/32
```

```bash
wg syncconf wg0 <(wg-quick strip wg0)
wg show
```

Each user's `AllowedIPs` on the hub must be a single `/32`. That's what pins their source address (layer 1 in 4.5).

### 4.7 Test from outside your home

From a VPN device with the tunnel up, ideally on a phone hotspot to prove it works from outside.

**Must work:**

1. `ping 10.99.0.2` reaches the Proxmox laptop through the hub.
2. `ping 192.168.10.1` reaches the lab gateway, which proves the lab route.
3. `https://10.99.0.2:8006` (or `https://192.168.10.1:8006`) opens the Proxmox UI.
4. From your own range only: `ssh root@10.99.0.2` gives a host shell.

**Must fail.** To prove the server side blocks it, temporarily add `192.168.1.0/24` and `0.0.0.0/1` to the client's `AllowedIPs`, so the client tries to send that traffic through the tunnel:

5. `ping 192.168.1.1` times out (home router).
6. `curl -m 5 http://192.168.1.1` times out.
7. `ping 1.1.1.1` times out (no internet through the tunnel).
8. `ping 10.99.0.11` times out from another user's device (no user ↔ user traffic).
9. From an address in `.20–.99`: `ssh root@10.99.0.2` times out.

Then remove the extra `AllowedIPs` again. On the VPS, `iptables -vnL WG-RELAY` shows the packet counters on the `DROP` lines going up.

### 4.8 Notes

- **The VPS decrypts and re-encrypts traffic.** WireGuard is point-to-point, so the hub sees lab traffic in plaintext as it relays it. That's fine for a practice lab, but keep the VPS patched and SSH key-only, and don't send anything sensitive of your own through it.
- **The VPS can reach the lab too**, because it holds the route. It still can't reach your home LAN, because the Proxmox host's `GOAD-VPN` chain applies to everything arriving on `wg0`. Treat VPS root as lab-admin level.
- **Remove a user or a lost device** by deleting its `[Peer]` block on the hub and running `wg syncconf` again. Remove their Proxmox account with `pveum user delete alice@pve`.
- **Don't set `DNS =` in client configs.** Otherwise all of the user's DNS depends on the lab DCs being up. Part 9.2 sets up split DNS for lab names only.

## Part 5 — Automation user, pools and ISOs

Packer and Terraform talk to the Proxmox API as a dedicated user, and need two resource pools plus three ISOs in `local`. Everything here runs on the host.

### 5.1 API user and pools

```bash
pveum user add infra_as_code@pve --comment "GOAD packer/terraform"
pveum passwd infra_as_code@pve            # choose a strong password, you'll reuse it
pveum acl modify / --users infra_as_code@pve --roles Administrator
pveum pool add GOAD --comment "GOAD lab VMs"
pveum pool add Templates --comment "Packer templates"
```

**Why Administrator instead of the custom "Packer" role from Mayfly's guide:** that role lists `VM.Monitor`, which Proxmox VE 9 removed. It was replaced by `Sys.Audit` and the new `VM.GuestAgent.*` privileges, so the old `pveum roleadd` line fails on 9.x. Never hand this account to VPN users: it has full rights, and the web UI is reachable over the tunnel.

### 5.2 Download the ISOs to the host

The file names must match exactly what GOAD's Packer files reference.

```bash
cd /var/lib/vz/template/iso
# Windows Server 2019 Evaluation (180-day), ~5 GB
wget -O windows_server2019_x64FREE_en-us.iso \
  "https://software-static.download.prss.microsoft.com/dbazure/988969d5-f34g-4e03-ac9d-1f9786c66749/17763.3650.221105-1748.rs5_release_svc_refresh_SERVER_EVAL_x64FRE_en-us.iso"
# VirtIO drivers + QEMU guest agent for Windows
wget -O virtio-win.iso \
  https://fedorapeople.org/groups/virt/virtio-win/direct-downloads/stable-virtio/virtio-win.iso
ls -lh
```

If Microsoft has moved the Server 2019 link, get the **English, 64-bit ISO** from the [Microsoft Evaluation Center](https://www.microsoft.com/en-us/evalcenter/download-windows-server-2019) and save it under the same name. The third ISO, `scripts_withcloudinit.iso`, is generated in Part 7.

GOAD-Light only uses the Server 2019 template, so the 2016 and Windows 10 ISOs are not needed.

## Part 6 — Provisioning container

An Ubuntu 24.04 LXC container at `192.168.10.2` holds Packer, Terraform, Ansible and the GOAD repo. That keeps the Proxmox host clean, and puts the tooling on the same VLAN as the VMs it builds.

### 6.1 Create the container (on the host)

```bash
pveam update
pveam available --section system | grep ubuntu-24.04
# download using the exact file name listed, for example:
pveam download local ubuntu-24.04-standard_24.04-2_amd64.tar.zst

pct create 900 local:vztmpl/ubuntu-24.04-standard_24.04-2_amd64.tar.zst \
  --hostname provisioning --cores 2 --memory 2048 --swap 512 \
  --rootfs local:20 --unprivileged 1 --features nesting=1 \
  --net0 name=eth0,bridge=vmbr3,tag=10,ip=192.168.10.2/24,gw=192.168.10.1 \
  --nameserver 192.168.10.1 --onboot 1
pct start 900
pct enter 900
```

The container uses VMID 900 so that ID 100 stays free; Packer's template will usually take it. Its IP must stay `192.168.10.2`, because `GOAD-IN` only allows API access from that address. It's created outside pool **GOAD**, so VPN users with `PVEVMUser` on that pool can't see it. To get back into it later from one of your own VPN devices: `ssh root@10.99.0.2`, then `pct enter 900`.

### 6.2 Install the tooling (inside the container)

```bash
apt update && apt full-upgrade -y
apt install -y git vim tmux curl wget gnupg lsb-release genisoimage sshpass \
  python3-venv python3-pip dnsutils netcat-openbsd

# HashiCorp repo for Packer + Terraform
wget -O- https://apt.releases.hashicorp.com/gpg | \
  gpg --dearmor -o /usr/share/keyrings/hashicorp-archive-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/hashicorp-archive-keyring.gpg] https://apt.releases.hashicorp.com $(lsb_release -cs) main" \
  > /etc/apt/sources.list.d/hashicorp.list
apt update && apt install -y packer terraform

packer version && terraform version && mkisofs --version | head -1

cd /root && git clone https://github.com/Orange-Cyberdefense/GOAD.git
```

`genisoimage` provides the `mkisofs` command that GOAD's ISO script calls. You don't install Ansible by hand: `goad.sh` creates its own Python venv with the right `ansible-core` version on first run.

### 6.3 Sanity and isolation checks

```bash
getent hosts github.com                                   # DNS via dnsmasq works
curl -sk -o /dev/null -w '%{http_code}\n' https://192.168.10.1:8006/api2/json/version   # 401 = API reachable
# These two must FAIL (time out), which proves the lab isolation works:
curl -sk -m 5 https://192.168.1.50:8006 ; echo "exit=$?"  # host mgmt IP blocked (exit 28)
ping -c2 -W2 192.168.1.1                                  # home router blocked
```

## Part 7 — Build the Windows Server 2019 template with Packer

Packer installs Windows unattended, adds the VirtIO drivers, QEMU guest agent and cloudbase-init, runs sysprep, and saves the result as a Proxmox template. GOAD clones that template for all three lab VMs. Run the steps inside the container unless they say otherwise.

### 7.1 Add cloudbase-init and build the helper ISOs

```bash
cd /root/GOAD/packer/proxmox/scripts/sysprep
wget https://cloudbase.it/downloads/CloudbaseInitSetup_Stable_x64.msi

cd /root/GOAD/packer/proxmox
./build_proxmox_iso.sh
ls -lh iso/    # need Autounattend_winserver2019_cloudinit.iso + scripts_withcloudinit.iso
```

The script also tries to build Windows 11 media whose answer files aren't in the repo. Errors on those lines are harmless. It writes the new checksum into `windows_server2019_proxmox_cloudinit.pkvars.hcl` for you.

Then copy the scripts ISO into the host's ISO storage. **Run this on the host:**

```bash
pct pull 900 /root/GOAD/packer/proxmox/iso/scripts_withcloudinit.iso \
  /var/lib/vz/template/iso/scripts_withcloudinit.iso
```

### 7.2 Point Packer at your Proxmox

```bash
cd /root/GOAD/packer/proxmox
cp config.auto.pkrvars.hcl.template config.auto.pkrvars.hcl
vim config.auto.pkrvars.hcl
```

```hcl
proxmox_url             = "https://192.168.10.1:8006/api2/json"
proxmox_username        = "infra_as_code@pve"
proxmox_password        = "YOUR_INFRA_AS_CODE_PASSWORD"
proxmox_skip_tls_verify = "true"
proxmox_node            = "goad"
proxmox_pool            = "Templates"
proxmox_iso_storage     = "local"
proxmox_vm_storage      = "local"
```

`proxmox_node` must match your node name exactly, and `proxmox_vm_storage` is `local` because you removed `local-lvm` in Part 2.2. The Packer file already hard-codes bridge `vmbr3` and VLAN tag `10`, which match Part 3.

### 7.3 Build

The build runs for a long time, so start it inside tmux:

```bash
tmux new -s packer
cd /root/GOAD/packer/proxmox
packer init .
packer validate -var-file=windows_server2019_proxmox_cloudinit.pkvars.hcl .
packer build    -var-file=windows_server2019_proxmox_cloudinit.pkvars.hcl .
```

If you disconnect, reattach with `tmux attach -t packer`. While it runs, you can watch the VM's **Console** in the Proxmox UI.

1. Windows installs from the answer file.
2. It gets a DHCP address (`192.168.10.100–200`) from dnsmasq.
3. Packer connects over WinRM as `vagrant`/`vagrant`.
4. Packer installs cloudbase-init, syspreps and shuts the VM down.
5. Packer converts it to the template **WinServer2019x64-cloudinit-qcow2** in pool **Templates**.

Expect 30–60 minutes.

### 7.4 Note the template VMID

On the host, run `qm list`, or look in **Datacenter → Pools → Templates**. The template is usually **100**, because the container took 900. You need this number in Part 8.

## Part 8 — Configure and install GOAD-Light

`goad.sh` drives the rest. It renders the Terraform files and clones the template into DC01, DC02 and SRV02 with static IPs (via cloud-init). Then it runs the Ansible playbooks that build the two domains and plant the vulnerabilities. Run everything in the container.

### 8.1 First run (creates config + venv)

```bash
cd /root/GOAD
./goad.sh -t check -l GOAD-Light -p proxmox -ip 192.168.10
```

The first run creates `~/.goad/goad.ini` and a Python venv in `~/.goad/.venv`, and installs the Ansible collections. This takes a few minutes. If requirements fail to install, delete `~/.goad/.venv` and rerun.

### 8.2 Edit `~/.goad/goad.ini`

Change these values and leave the other sections alone:

```ini
[default]
lab = GOAD-Light
provider = proxmox
provisioner = local
ip_range = 192.168.10

[proxmox]
pm_api_url = https://192.168.10.1:8006/api2/json
pm_user = infra_as_code@pve
; optional: saves typing it for status/start/stop (write any % as %%)
pm_pass = YOUR_INFRA_AS_CODE_PASSWORD
pm_node = goad
pm_pool = GOAD
pm_full_clone = false
pm_storage = local
pm_vlan = 10
pm_network_bridge = vmbr3
pm_network_model = e1000

[proxmox_templates_id]
; the VMID you noted in Part 7.4
winserver2019_x64 = 100
```

Then run `chmod 600 ~/.goad/goad.ini`. The template ID is the setting people most often miss: the default is `201900`, and Terraform fails if no VM has that ID.

### 8.3 Optional: keyboard layout

GOAD defaults the Windows keyboard to French first. Edit `/root/GOAD/globalsettings.ini`:

```ini
keyboard_layouts=["00000409"]
```

That gives US only. Add `"00010418"` to the list if you also want Romanian (Standard).

### 8.4 Install

Keep the laptop on AC. Provisioning is the RAM and CPU peak.

```bash
tmux new -s goad
cd /root/GOAD
export TF_VAR_pm_password='YOUR_INFRA_AS_CODE_PASSWORD'   # Terraform reads it from here
./goad.sh -t check   -l GOAD-Light -p proxmox -ip 192.168.10
./goad.sh -t install -l GOAD-Light -p proxmox -ip 192.168.10
```

What happens:

1. `terraform init/plan/apply` runs. Type `yes` when apply asks, and the 3 VMs appear in pool **GOAD**.
2. Ansible configures them: DCs, child domain, trusts, users, ACLs, MSSQL, IIS, the bots. This takes about 1–2 h on a laptop, with many reboots. The VMs download installers during this step, which is why the lab has outbound internet through the host's NAT.
3. GOAD records the deployment as an _instance_ under `/root/GOAD/workspace/`.

The install is only complete when the final play recap shows `failed=0` and `unreachable=0` for all three hosts. A partly provisioned lab can look fine, but scenarios that depend on later playbooks won't work.

### 8.5 If Ansible stops partway

WinRM timeouts during reboots are common, and re-running is safe. You don't need to rebuild the VMs:

```bash
cd /root/GOAD && ./goad.sh
# in the GOAD console:
list                  # shows your instance id
load <instance_id>
provision_lab         # re-runs all playbooks against the existing VMs
status
```

Repeat until the recap is clean.

### 8.6 Snapshot the clean lab

Take the baseline only after Part 10's checks pass, so you never roll back to a broken state. On the host:

```bash
qm list                                    # map VMIDs: DC01 kingslanding, DC02 winterfell, SRV02 castelblack
LAB="101 102 103"                          # use your IDs, DC01 first
for id in $LAB; do qm shutdown $id; done   # wait until all three show "stopped"
for id in $LAB; do qm snapshot $id clean-install --description "GOAD-Light clean baseline"; done
for id in $LAB; do qm start $id; sleep 60; done
```

**Always snapshot and roll back all three VMs together.** Rolling back a single DC against the others causes AD replication (USN rollback) and machine-account password mismatches. Those break the trust and the domain-joined server in ways that look like lab bugs. Powered-off snapshots are also smaller and faster than live ones with RAM state.

## Part 9 — Using the lab over the VPN

### 9.1 What works over the tunnel

`192.168.10.0/24` behaves like a routed network for every VPN user. Anything that runs over unicast TCP/UDP works as normal: scanning, SMB, LDAP, Kerberos, MSSQL, HTTP to IIS, WinRM, and RDP to the servers. Because nothing is NATed, lab machines can also open connections back to a user's tunnel IP.

Things to know:

- **Layer-2 scenarios don't cross a routed VPN.** Some GOAD-Light paths start from broadcast or multicast traffic on the lab segment: LLMNR/NBT-NS/mDNS name-resolution poisoning (fed by GOAD's `robb.stark` and `eddard.stark` bots), IPv6 DHCP/RA-based attacks and ARP spoofing. A machine connected over WireGuard never sees that traffic, so those starting points can't be done from a VPN client. Everything that's reachable over unicast can. If you later want those paths too, the attacking machine needs layer-2 presence in VLAN 10: either a small Linux VM on `vmbr3` tag 10, or the VLAN extended over the tunnel to your laptop (e.g. VXLAN inside WireGuard).
- **Callback listeners:** the lab can reach VPN users, but their own OS firewall usually blocks inbound connections on the WireGuard interface. Windows classifies it as a Public network. Allow the specific listener port, and remember that ports 445 and 80 are often already taken on Windows.
- **Kerberos needs synced clocks** (9.3).

### 9.2 Lab DNS on VPN clients

Send only the lab domain to DC01 and leave the rest of the client's DNS alone. DC01 is authoritative for the forest root and forwards `north.` lookups to winterfell.

- **Linux (systemd-resolved):** the `PostUp` lines from Part 4.6 do this.
- **Windows** (admin PowerShell, tunnel up): `Add-DnsClientNrptRule -Namespace ".sevenkingdoms.local" -NameServers "192.168.10.10"`. Remove it later with `Get-DnsClientNrptRule | Remove-DnsClientNrptRule`.
- **macOS:** `sudo mkdir -p /etc/resolver && echo "nameserver 192.168.10.10" | sudo tee /etc/resolver/sevenkingdoms.local`. Some tools bypass this for `.local`, so query the DC directly when in doubt.
- **Any OS, fallback:** `nslookup winterfell.north.sevenkingdoms.local 192.168.10.10`, or hosts-file entries for the three machines and both domain names.

### 9.3 Time sync

Kerberos rejects requests from clocks more than 5 minutes off the DCs. DC01 is the forest's time source; it syncs to internet time through the NAT and serves NTP on UDP 123. Normal internet time sync on the client is usually enough. If you see clock-skew errors, compare clocks with `ntpdate -q 192.168.10.10` on Linux or `w32tm /stripchart /computer:192.168.10.10 /samples:3` on Windows. Then resync the client, or point its NTP at `192.168.10.10` while you work in the lab.

### 9.4 Day-to-day operations

| Task                           | How                                                                                                                                                                              |
| ------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Start / stop the lab           | In the container: `./goad.sh -t start` / `./goad.sh -t stop`, or select pool **GOAD** in the UI                                                                                  |
| Check status and IPs           | `./goad.sh -t status`                                                                                                                                                            |
| Roll back after a session      | On the host, all three together: `for id in $LAB; do qm stop $id; done; for id in $LAB; do qm rollback $id clean-install; done; for id in $LAB; do qm start $id; sleep 60; done` |
| Re-run provisioning            | `./goad.sh` → `load <id>` → `provision_lab`                                                                                                                                      |
| Rebuild from scratch           | `./goad.sh` → `load <id>` → `destroy`, then Part 8.4 again; the template is reused. Retake the snapshot (8.6).                                                                   |
| Windows eval expiry (180 days) | Check with `slmgr /dlv`; run `slmgr /rearm` as admin and reboot, or rebuild                                                                                                      |
| Tunnel health                  | `wg show` on the VPS: every active peer should have a handshake younger than ~2 min                                                                                              |
| Add a VPN user                 | Address from the right range (4.6), `[Peer]` on the hub, `wg syncconf`, Proxmox account with `PVEVMUser` on `/pool/GOAD` (4.5)                                                   |
| Remove a VPN user              | Delete their `[Peer]` on the hub, `wg syncconf`, then `pveum user delete <user>@pve`                                                                                             |
| Verify the isolation           | Re-run the "must fail" tests in 4.7 after any firewall change                                                                                                                    |
| Update Proxmox                 | `apt update && apt full-upgrade` monthly                                                                                                                                         |
| Update the VPS                 | `apt update && apt full-upgrade` monthly, or enable `unattended-upgrades`                                                                                                        |
| Shut down the laptop           | `shutdown -h now` on the host; running VMs are shut down cleanly first. `wg-quick@wg0` and the iptables rules come back on boot.                                                 |

## Part 10 — End-to-end acceptance checks

Run these once after Part 8, before you take the clean snapshot. Together they show that every component GOAD-Light's scenarios depend on is built and reachable over the VPN, and that the isolation holds. Give the VMs about 10 minutes after boot so services and GOAD's scheduled bot tasks are running.

**1. Build state (container):**

```bash
cd /root/GOAD && ./goad.sh -t status     # DC01, DC02, SRV02 running with .10/.11/.22
```

**2. Directory and DNS (from a VPN client, and from the container):**

```bash
dig +short kingslanding.sevenkingdoms.local @192.168.10.10           # 192.168.10.10
dig +short winterfell.north.sevenkingdoms.local @192.168.10.11       # 192.168.10.11
dig +short castelblack.north.sevenkingdoms.local @192.168.10.11      # 192.168.10.22
dig +short SRV _ldap._tcp.dc._msdcs.sevenkingdoms.local @192.168.10.10
dig +short SRV _ldap._tcp.dc._msdcs.north.sevenkingdoms.local @192.168.10.11
```

On Windows clients, use `Resolve-DnsName <name> -Server 192.168.10.10` instead.

**3. Service reachability (from a VPN client, and from the container):**

```bash
for p in 53 88 135 389 445 636 3268; do nc -zvw2 192.168.10.10 $p; done   # DC01
for p in 53 88 135 389 445 636 3268; do nc -zvw2 192.168.10.11 $p; done   # DC02
for p in 80 135 445 1433 3389 5985;  do nc -zvw2 192.168.10.22 $p; done   # SRV02: IIS, SMB, MSSQL, RDP, WinRM
```

All should report `succeeded` or `open`. On Windows clients, use `Test-NetConnection 192.168.10.22 -Port 1433`. If a port answers from the container but not from the VPN, see the Windows Firewall row in Troubleshooting.

**4. Trust and domain health** (DC01 **Console** in Proxmox, PowerShell as Administrator):

```powershell
nltest /domain_trusts            # lists north.sevenkingdoms.local as a direct trust
repadmin /replsummary            # 0 failures
nltest /sc_verify:north.sevenkingdoms.local
```

**5. Return path (lab → VPN user).** On your VPN laptop run `nc -lvnp 8080`, and allow it in your local firewall. Then on SRV02's console:

```powershell
Test-NetConnection 10.99.0.10 -Port 8080      # TcpTestSucceeded : True
```

**6. Lab isolation (must fail),** still on SRV02:

```powershell
Test-NetConnection 192.168.1.1  -Port 80      # False  - home router blocked
Test-NetConnection 192.168.1.50 -Port 8006    # False  - hypervisor blocked
Test-NetConnection 192.168.10.1 -Port 8006    # False  - API blocked for lab VMs
Resolve-DnsName www.microsoft.com             # resolves - internet via NAT works
```

**7. VPN isolation (must fail):** the "must fail" tests in Part 4.7.

**8. Time:** the client's clock is within a few seconds of `192.168.10.10` (9.3).

When all eight pass, take the snapshot in Part 8.6.

## Troubleshooting

Most failures come down to a few things: no DHCP lease during the Packer build, a wrong template ID in `goad.ini`, Ansible WinRM timeouts, too little RAM, and on the remote side, a missing route or allowance somewhere along the client → VPS → Proxmox → lab path.

| Symptom                                                         | Likely cause                                             | Fix                                                                                                                                                                                          |
| --------------------------------------------------------------- | -------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Packer: `403 Permission check failed`                           | API user lacks rights                                    | `pveum user permissions infra_as_code@pve`; re-run the `acl modify … Administrator` line from 5.1                                                                                            |
| Packer/Terraform: API connection times out                      | Container IP isn't `192.168.10.2`, so `GOAD-IN` drops it | `pct config 900`; fix the IP, or change `PROV=` in `goad-nat.sh` and re-run it                                                                                                               |
| Packer: `storage 'local-lvm' does not exist`                    | Template config still says `local-lvm`                   | Set `proxmox_vm_storage = "local"` (7.2)                                                                                                                                                     |
| Packer waits forever on `Waiting for WinRM`                     | Build VM has no IP                                       | `systemctl status dnsmasq`; `iptables -S GOAD-IN` must allow udp 67; check the VM NIC is `vmbr3` + tag 10; **Summary** shows an IP once the guest agent installs                             |
| Windows setup can't find a disk or stops at the language screen | ISO name or virtio ISO wrong                             | File names must be exactly `windows_server2019_x64FREE_en-us.iso` and `virtio-win.iso` in `local`; use the en-US ISO                                                                         |
| `packer init`/`validate` errors about plugin options            | Newer Packer Proxmox plugin changed syntax               | Check the [GOAD issues](https://github.com/Orange-Cyberdefense/GOAD/issues) for the current fix or a plugin version pin                                                                      |
| Terraform: clone of VM `201900` fails / VM `-1`                 | Template ID not set                                      | Set `winserver2019_x64 = <VMID>` under `[proxmox_templates_id]` (8.2)                                                                                                                        |
| Terraform prompts for `var.pm_password`                         | Not exported                                             | `export TF_VAR_pm_password='…'` before `goad.sh`                                                                                                                                             |
| Ansible: `unreachable` / WinRM timeout                          | Reboot mid-play, slow laptop                             | Re-run `provision_lab` (8.5) until the recap is clean; confirm the VM shows its static IP in **Summary** and pings from the container                                                        |
| Ansible fails on downloads (MSSQL, packages)                    | Lab has no internet                                      | `sysctl net.ipv4.ip_forward` → `1`; run `/usr/local/sbin/goad-nat.sh`; check `iptables -t nat -S POSTROUTING`                                                                                |
| VPS `wg show`: no handshake from Proxmox                        | Wrong key or endpoint, or UDP 51820 blocked              | Compare public keys on both ends; check the provider firewall and `ufw status`; `journalctl -u wg-quick@wg0` on both                                                                         |
| Client handshakes but can't reach `10.99.0.2`                   | Relay policy not loaded or forwarding off                | VPS: `sysctl net.ipv4.ip_forward` → `1`; `iptables -S WG-RELAY` exists and `iptables -S FORWARD` jumps to it first; restart `wg-quick@wg0`                                                   |
| Client reaches `10.99.0.2` but not `192.168.10.x`               | Lab route missing on hub or client                       | The hub's Proxmox peer has `192.168.10.0/24` in `AllowedIPs`; the client's `AllowedIPs` includes it; `ip route` on the VPS shows `192.168.10.0/24 dev wg0`                                   |
| Proxmox UI works over the tunnel, lab VMs don't answer          | Lab replies dropped                                      | `iptables -S GOAD-ISO` must show the `10.99.0.0/24 RETURN` line _before_ the `10.0.0.0/8 DROP`                                                                                               |
| Your own device can't SSH into the host                         | Address outside `10.99.0.10–19`                          | Give the device an address in the owner range, or widen `OWNER=` in `goad-nat.sh` and re-run it                                                                                              |
| A "must fail" test in 4.7 succeeds                              | Rule missing or bypassed                                 | `iptables -vnL GOAD-VPN` on Proxmox and `iptables -vnL WG-RELAY` on the VPS; make sure nobody added `192.168.1.0/24` to the hub's Proxmox peer; re-run `goad-nat.sh`                         |
| A VPN user can open a node Shell in the web UI                  | They're using root or an over-privileged account         | Give them their own `@pve` user with only `PVEVMUser` on `/pool/GOAD` (4.5); `pveum user permissions <user>@pve` to verify                                                                   |
| A port answers from the container but not from the VPN          | Windows Firewall rule scoped to "Local subnet"           | `10.99.0.x` isn't local to the lab. On that VM, widen the rule's remote-address scope                                                                                                        |
| RDP freezes, large SMB/LDAP transfers stall                     | MTU / fragmentation                                      | `MTU = 1380` on all peers; check the MSS clamp with `iptables -t mangle -S FORWARD` on Proxmox; try `1280` on mobile links                                                                   |
| Kerberos `KRB_AP_ERR_SKEW` / clock skew                         | Client clock off by > 5 min                              | Resync the client's clock (9.3)                                                                                                                                                              |
| Lab names don't resolve on a client                             | No split DNS                                             | Set it up per OS (9.2) or query `192.168.10.10` directly                                                                                                                                     |
| Tunnel works at home but not on another network                 | That network also uses `192.168.10.0/24`                 | Overlapping subnets clash. Pick another lab range before installing (e.g. `192.168.57`) and change it in Part 3, dnsmasq, `hub-fw.sh`, the hub and client `AllowedIPs`, `ip_range` and `-ip` |
| Trust or domain-joined server broken after a rollback           | Only some VMs were rolled back                           | Roll back all three to the same snapshot (8.6); if already broken, roll all three back again                                                                                                 |
| Everything remote broke after enabling the Proxmox firewall     | pve-firewall default policies                            | Disable it again, or recreate the forwarding and INPUT allowances in its rules                                                                                                               |
| VMs freeze or get OOM-killed                                    | RAM exhausted                                            | Check `free -h`; on 16 GB, lower SRV02 `memory` in `ad/GOAD-Light/providers/proxmox/windows.tf` before installing                                                                            |
| Laptop sleeps when the lid closes                               | logind not reloaded                                      | Redo 2.3, then `systemctl restart systemd-logind`                                                                                                                                            |

## Appendix A — Retiring the VPS

If you rented the VPS only for a fixed period, set a reminder a few days before the billing period ends, then:

1. Take a final snapshot of the lab if you want to resume later; the lab itself doesn't depend on the VPS.
2. On Proxmox, run `systemctl disable --now wg-quick@wg0`. The `wg0` rules in `goad-nat.sh` can stay; they do nothing without the interface.
3. **Delete** (terminate/destroy) the VPS in the provider panel. Powering it off can still bill for disk and IP.
4. Ask VPN users to remove the tunnel, and delete their Proxmox accounts.

To bring remote access back later, rent a new VPS and repeat Part 4. The laptop's key in `/etc/wireguard/pve.key` can be reused; only `VPS_PUBLIC_KEY` and `VPS_IP` change on the Proxmox side.

## Sources

- [GOAD — Proxmox provider docs](https://orange-cyberdefense.github.io/GOAD/providers/proxmox/)
- [GOAD — GOAD-Light lab](https://orange-cyberdefense.github.io/GOAD/labs/GOAD-Light/)
- [GOAD repository](https://github.com/Orange-Cyberdefense/GOAD): `packer/proxmox/`, `template/provider/proxmox/`, `ad/GOAD-Light/providers/proxmox/`, `goad/config.py`
- [Mayfly — GOAD on Proxmox series (parts 1–5)](https://mayfly277.github.io/categories/proxmox/)
- [Proxmox VE 9.2 release announcement](https://www.proxmox.com/en/about/company-details/press-releases/proxmox-virtual-environment-9-2)
- [Proxmox downloads](https://www.proxmox.com/en/downloads)
- [Proxmox VE — User management and permissions](https://pve.proxmox.com/wiki/User_Management)
- [pve-devel: privileges — drop VM.Monitor](https://lists.proxmox.com/pipermail/pve-devel/2025-July/073215.html)
- [WireGuard — Quick start](https://www.wireguard.com/quickstart/)
- [WireGuard — Installation](https://www.wireguard.com/install/)
