#!/usr/bin/env python3
"""Generate Clash YAML + share URIs + QR codes for the DediRock VPS node.
Reads UUID / Hy2 password at runtime from ~/workspace/vpn/run/*.txt.
REALITY public key / short-id are client-side (public) values, stored here.
Outputs (all under ~/workspace/vpn/):
  dedirock-clash.yaml        Clash config with all three nodes
  dedirock-subscription.txt  vless:// + hysteria2:// + vless:// (WS via CF) URIs, one per line
  shadowrocket.txt           base64 of dedirock-subscription.txt — Shadowrocket
                             subscription (add once as a subscription URL, update
                             pulls new nodes; same 11 nodes, same names)
  dedirock-vless.png         QR of the VLESS URI
  dedirock-hy2.png           QR of the Hysteria2 URI
  dedirock-vless-ws.png      QR of the VLESS-WS (via Cloudflare) URI
"""
import base64
import urllib.parse
from pathlib import Path

RUN = Path('/home/hatch/workspace/vpn/run')
OUT = Path('/home/hatch/workspace/vpn')
IP = '203.0.113.10'
DOMAIN = 'example.com'  # Hy2 SNI only (LE cert); node server addresses use IP
# (2026-11-09 23:16 fix: client DNS can't be trusted — proxy server address must
# be a bare IP so mihomo can dial without resolving anything first)

# REALITY (VLESS) — handshake target www.apple.com (TLS 1.3 + h2, verified)
REALITY_SNI = 'www.apple.com'
REALITY_FP = 'chrome'
REALITY_PUBKEY = 'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
REALITY_SHORTID = '0000000000000000'

# Tokyo (AWS Lightsail tokyo-1, 2026-11-16): same UUID + Hy2 password as
# DediRock (one credential set across all nodes, per 2026-11-13 共用 UUID
# decision); own REALITY keypair + own LE cert for tokyo.example.com.
TOKYO_IP = '203.0.113.11'
TOKYO_DOMAIN = 'tokyo.example.com'  # Hy2 SNI only (LE cert); node server addresses use IP
TOKYO_REALITY_PUBKEY = 'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
TOKYO_REALITY_SHORTID = '0000000000000000'

# Jakarta (Azure for Students jakarta-1, 2026-11-25): same UUID + Hy2 password;
# own REALITY keypair + own LE cert for jakarta.example.com.
JAKARTA_IP = '203.0.113.14'
JAKARTA_DOMAIN = 'jakarta.example.com'  # Hy2 SNI only (LE cert); node server addresses use IP
JAKARTA_REALITY_PUBKEY = 'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
JAKARTA_REALITY_SHORTID = '0000000000000000'

# Sweden (Azure for Students sweden-1, 2026-11-25): same UUID + Hy2 password;
# own REALITY keypair + own LE cert for sweden.example.com.
SWEDEN_IP = '203.0.113.15'
SWEDEN_DOMAIN = 'sweden.example.com'  # Hy2 SNI only (LE cert); node server addresses use IP
SWEDEN_REALITY_PUBKEY = 'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
SWEDEN_REALITY_SHORTID = '0000000000000000'

# GCP (e2-micro gcp-landing-1, 2026-11-26): same UUID + Hy2 password; own
# REALITY keypair + own LE cert for gcp.example.com. PRIVATE node — user
# only (2026-11-26, user: the GCP node costs money (IPv4 $3.65/mo from the
# $10 credit), keep it out of the friend's subscription and out of v2ray.txt).
# It goes ONLY into the private clash-me.yaml (13 nodes), never into the
# shared clash.yaml / shadowrocket.txt.
GCP_IP = '203.0.113.12'
GCP_DOMAIN = 'gcp.example.com'  # Hy2 SNI only (LE cert); node server addresses use IP
GCP_REALITY_PUBKEY = 'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
GCP_REALITY_SHORTID = '0000000000000000'

# switched.cloud (switched-1, 2026-12-01): free container, France 1, Debian 13,
# 1.5 CPU / 4GB / 10GB, shared IPv4 (no dedicated IP) + 10 forwarded ports.
# PRIVATE node — user only (2026-12-01, user: "只加给我自己那个链接").
# Goes ONLY into the private clash-me.yaml, never into the shared clash.yaml /
# shadowrocket.txt / v2ray.txt. VLESS REALITY (TCP 22410) + Hy2 (UDP 22411,
# self-signed cert -> client must skip-cert-verify). Server address MUST be
# the hostname fr1.switched.cloud (shared IP, port is what routes to this
# container); the bare-IP rule does not apply here. Runtime 3 days
# (to 2026-12-04 12:01), kept alive by daily check-in Cloud Tokens.
# Verified working 2026-12-01 20:24 (egress 203.0.113.13, FR).
SWITCHED_HOST = 'fr1.switched.cloud'
SWITCHED_VLESS_PORT = 22410
SWITCHED_HY2_PORT = 22411
SWITCHED_REALITY_PUBKEY = 'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
SWITCHED_REALITY_SHORTID = '0000000000000000'

uuid = (RUN / 'uuid.txt').read_text().strip()
hy2pass = (RUN / 'hy2pass.txt').read_text().strip()
cloady_uuid = (RUN / 'cloady-uuid.txt').read_text().strip()
CLOADY_DOMAIN = 'cloady-example-1.cloady.io'
CLOADY_PATH = '/airport'
cloady_de_uuid = (RUN / 'cloady-de-uuid.txt').read_text().strip()
CLOADY_DE_DOMAIN = 'cloady-example-2.cloady.io'
CLOADY_DE_PATH = '/airport'

# Friendly node names: region first, then role within the region (2026-11-16,
# user asked for this — "东京亚马逊-主线路、东京亚马逊-备用线路。洛杉矶-主线路这样明明"):
# region(+provider) + 主线路/备用线路. Fallback order is unchanged (Tokyo first).
NAME_TOKYO_MAIN = '东京亚马逊-主线路'        # Hy2, tried first (AWS Tokyo)
NAME_TOKYO_BACKUP = '东京亚马逊-备用线路'     # VLESS TCP REALITY, tried second (AWS Tokyo)
NAME_MAIN = '洛杉矶-主线路'        # Hy2, tried 5th (DediRock LA)
NAME_BACKUP = '洛杉矶-备用线路'     # VLESS TCP REALITY, tried 6th (DediRock LA)
NAME_ANTIBLOCK = '洛杉矶-备用线路2'  # VLESS-WS via Cloudflare, tried 7th (DediRock LA)
NAME_CLOADY = '美东-备用线路'   # Cloady US East free tier (VLESS-WS-TLS), tried 10th
NAME_CLOADY_DE = '德国-备用线路'  # Cloady Germany free tier (VLESS-WS-TLS), tried last
NAME_JAKARTA_MAIN = '雅加达微软-主线路'     # Hy2, tried third (Azure Indonesia Central)
NAME_JAKARTA_BACKUP = '雅加达微软-备用线路'  # VLESS TCP REALITY, tried 4th (Azure Indonesia Central)
NAME_SWEDEN_MAIN = '瑞典微软-主线路'       # Hy2, tried 8th (Azure Sweden Central)
NAME_SWEDEN_BACKUP = '瑞典微软-备用线路'    # VLESS TCP REALITY, tried 9th (Azure Sweden Central)
NAME_GCP_MAIN = '俄勒冈谷歌-主线路'       # Hy2, tried 10th (GCP us-west1-b, PRIVATE — user only)
NAME_GCP_BACKUP = '俄勒冈谷歌-备用线路'    # VLESS TCP REALITY, tried 11th (GCP us-west1-b, PRIVATE — user only)
NAME_SWITCHED_MAIN = '法国switched-主线路'   # Hy2, PRIVATE — user only (switched.cloud fr1, 2026-12-01)
NAME_SWITCHED_BACKUP = '法国switched-备用线路'  # VLESS TCP REALITY, PRIVATE — user only (switched.cloud fr1, 2026-12-01)
def frag(name):
    return urllib.parse.quote(name, safe='')

vless_params = urllib.parse.urlencode({
    'encryption': 'none',
    'security': 'reality',
    'sni': REALITY_SNI,
    'fp': REALITY_FP,
    'pbk': REALITY_PUBKEY,
    'sid': REALITY_SHORTID,
    'type': 'tcp',
    'flow': 'xtls-rprx-vision',
}, safe='')
vless_uri = f'vless://{uuid}@{IP}:443?{vless_params}#{frag(NAME_BACKUP)}'

hy2_params = urllib.parse.urlencode({'sni': DOMAIN}, safe='')
hy2_uri = f'hysteria2://{hy2pass}@{IP}:443/?{hy2_params}#{frag(NAME_MAIN)}'

# VLESS + WS + TLS via Cloudflare (3rd node, 2026-11-10): client dials the
# domain (CF edge, port 8443), CF forwards /vless-ws to sing-box 127.0.0.1:10000.
# Exit IP is still the VPS (203.0.113.10); CF only hides the connection IP.
WS_PATH = '/vless-ws'
ws_params = urllib.parse.urlencode({
    'encryption': 'none',
    'security': 'tls',
    'sni': DOMAIN,
    'fp': 'chrome',
    'type': 'ws',
    'path': WS_PATH,
    'host': DOMAIN,
}, safe='')
ws_uri = f'vless://{uuid}@{DOMAIN}:8443?{ws_params}#{frag(NAME_ANTIBLOCK)}'

# Cloady US East free node (2026-11-10): VLESS+WS+TLS via *.cloady.io, port 443.
# Own UUID (not the cloady-airport public default). 10GB/mo free (official).
cloady_params = urllib.parse.urlencode({
    'encryption': 'none',
    'security': 'tls',
    'sni': CLOADY_DOMAIN,
    'fp': 'chrome',
    'type': 'ws',
    'path': CLOADY_PATH,
    'host': CLOADY_DOMAIN,
}, safe='')
cloady_uri = f'vless://{cloady_uuid}@{CLOADY_DOMAIN}:443?{cloady_params}#{frag(NAME_CLOADY)}'

# Cloady Germany free node (2026-11-10): VLESS+WS+TLS via *.cloady.io, port 443.
# Own UUID (not the cloady-airport public default). 10GB/mo free (official).
cloady_de_params = urllib.parse.urlencode({
    'encryption': 'none',
    'security': 'tls',
    'sni': CLOADY_DE_DOMAIN,
    'fp': 'chrome',
    'type': 'ws',
    'path': CLOADY_DE_PATH,
    'host': CLOADY_DE_DOMAIN,
}, safe='')
cloady_de_uri = f'vless://{cloady_de_uuid}@{CLOADY_DE_DOMAIN}:443?{cloady_de_params}#{frag(NAME_CLOADY_DE)}'

# Tokyo nodes (2026-11-16): same UUID + Hy2 password as DediRock, own REALITY
# keypair, Hy2 SNI tokyo.example.com (LE cert on the Tokyo server).
tokyo_vless_params = urllib.parse.urlencode({
    'encryption': 'none',
    'security': 'reality',
    'sni': REALITY_SNI,
    'fp': REALITY_FP,
    'pbk': TOKYO_REALITY_PUBKEY,
    'sid': TOKYO_REALITY_SHORTID,
    'type': 'tcp',
    'flow': 'xtls-rprx-vision',
}, safe='')
tokyo_vless_uri = f'vless://{uuid}@{TOKYO_IP}:443?{tokyo_vless_params}#{frag(NAME_TOKYO_BACKUP)}'

tokyo_hy2_params = urllib.parse.urlencode({'sni': TOKYO_DOMAIN}, safe='')
tokyo_hy2_uri = f'hysteria2://{hy2pass}@{TOKYO_IP}:443/?{tokyo_hy2_params}#{frag(NAME_TOKYO_MAIN)}'

# Jakarta nodes (2026-11-25): same UUID + Hy2 password, own REALITY keypair,
# Hy2 SNI jakarta.example.com (LE cert on the Jakarta server).
jakarta_vless_params = urllib.parse.urlencode({
    'encryption': 'none',
    'security': 'reality',
    'sni': REALITY_SNI,
    'fp': REALITY_FP,
    'pbk': JAKARTA_REALITY_PUBKEY,
    'sid': JAKARTA_REALITY_SHORTID,
    'type': 'tcp',
    'flow': 'xtls-rprx-vision',
}, safe='')
jakarta_vless_uri = f'vless://{uuid}@{JAKARTA_IP}:443?{jakarta_vless_params}#{frag(NAME_JAKARTA_BACKUP)}'

jakarta_hy2_params = urllib.parse.urlencode({'sni': JAKARTA_DOMAIN}, safe='')
jakarta_hy2_uri = f'hysteria2://{hy2pass}@{JAKARTA_IP}:443/?{jakarta_hy2_params}#{frag(NAME_JAKARTA_MAIN)}'

# Sweden nodes (2026-11-25): same pattern, Hy2 SNI sweden.example.com.
sweden_vless_params = urllib.parse.urlencode({
    'encryption': 'none',
    'security': 'reality',
    'sni': REALITY_SNI,
    'fp': REALITY_FP,
    'pbk': SWEDEN_REALITY_PUBKEY,
    'sid': SWEDEN_REALITY_SHORTID,
    'type': 'tcp',
    'flow': 'xtls-rprx-vision',
}, safe='')
sweden_vless_uri = f'vless://{uuid}@{SWEDEN_IP}:443?{sweden_vless_params}#{frag(NAME_SWEDEN_BACKUP)}'

sweden_hy2_params = urllib.parse.urlencode({'sni': SWEDEN_DOMAIN}, safe='')
sweden_hy2_uri = f'hysteria2://{hy2pass}@{SWEDEN_IP}:443/?{sweden_hy2_params}#{frag(NAME_SWEDEN_MAIN)}'

# GCP nodes (2026-11-26): same pattern, Hy2 SNI gcp.example.com.
# PRIVATE — only used in the clash-me.yaml output below, never in sub_text.
gcp_vless_params = urllib.parse.urlencode({
    'encryption': 'none',
    'security': 'reality',
    'sni': REALITY_SNI,
    'fp': REALITY_FP,
    'pbk': GCP_REALITY_PUBKEY,
    'sid': GCP_REALITY_SHORTID,
    'type': 'tcp',
    'flow': 'xtls-rprx-vision',
}, safe='')
gcp_vless_uri = f'vless://{uuid}@{GCP_IP}:443?{gcp_vless_params}#{frag(NAME_GCP_BACKUP)}'

gcp_hy2_params = urllib.parse.urlencode({'sni': GCP_DOMAIN}, safe='')
gcp_hy2_uri = f'hysteria2://{hy2pass}@{GCP_IP}:443/?{gcp_hy2_params}#{frag(NAME_GCP_MAIN)}'

# FRIEND-ONLY sub_text (2026-12-02, option A — user chose "只去朋友1的，自己保留"):
# Azure URIs (jakarta_hy2/vless, sweden_hy2/vless) removed — Azure for Students
# is 100GB/mo free, overage $0.12/GB eats the $100 credit. Friend list is now
# 7 URIs (Tokyo 2, LA 3, Cloady 2). The user's private clash-me.yaml is
# unaffected (it is built from `clash`, not from sub_text).
sub_text = tokyo_hy2_uri + '\n' + tokyo_vless_uri + '\n' + vless_uri + '\n' + hy2_uri + '\n' + ws_uri + '\n' + cloady_uri + '\n' + cloady_de_uri + '\n'
(OUT / 'dedirock-subscription.txt').write_text(sub_text)
# Shadowrocket subscription: base64 of the same URI list (standard Shadowrocket
# subscription format). Hosted at https://example.com/shadowrocket.txt —
# add once in Shadowrocket (Subscribe), updates pull new nodes automatically.
(OUT / 'shadowrocket.txt').write_text(base64.b64encode(sub_text.encode()).decode() + '\n')

clash = f"""# Clash config — Tokyo (AWS Lightsail {TOKYO_IP} / {TOKYO_DOMAIN} for Hy2 SNI) + DediRock VPS (Los Angeles, {IP} / {DOMAIN} for Hy2 SNI)
# Tokyo (2026-11-16, first): VLESS (TCP+REALITY 443 + Vision flow, handshake {REALITY_SNI}) + Hysteria2 (UDP 443, Let's Encrypt cert, masquerade)
# DediRock LA: VLESS (TCP+REALITY 443 + Vision flow) + Hysteria2 (UDP 443, Let's Encrypt cert, masquerade)
# LA Hy2 port hopping (2026-11-19): nftables on the VPS redirects UDP 20000-30000 to 443;
# Clash hops across the range (hop-interval 30s); Shadowrocket URI stays on 443 (no hopping).
# + VLESS-WS (via Cloudflare, {DOMAIN}:8443/vless-ws — 5th node, 2026-11-10; exit IP still VPS)
# + Cloady US East free node (VLESS-WS-TLS, {CLOADY_DOMAIN}:443{CLOADY_PATH} — 10th node, 2026-11-10; 10GB/mo free)
# + Cloady Germany free node (VLESS-WS-TLS, {CLOADY_DE_DOMAIN}:443{CLOADY_DE_PATH} — 11th node, 2026-11-10; 10GB/mo free)
# + Jakarta Azure nodes (VLESS TCP+REALITY + Hy2, {JAKARTA_IP} / {JAKARTA_DOMAIN} — 3rd/4th nodes, 2026-11-25; free tier)
# + Sweden Azure nodes (VLESS TCP+REALITY + Hy2, {SWEDEN_IP} / {SWEDEN_DOMAIN} — 8th/9th nodes, 2026-11-25; free tier)
# Node names are region-first + role (2026-11-16, user asked): 东京亚马逊-主线路=Hy2, 东京亚马逊-备用线路=VLESS TCP,
# 雅加达微软-主线路=Hy2, 雅加达微软-备用线路=VLESS TCP (Azure Indonesia Central, 2026-11-25),
# 洛杉矶-主线路=Hy2, 洛杉矶-备用线路=VLESS TCP, 洛杉矶-备用线路2=VLESS-WS via CF,
# 瑞典微软-主线路=Hy2, 瑞典微软-备用线路=VLESS TCP (Azure Sweden Central, 2026-11-25),
# 美东-备用线路=Cloady US East, 德国-备用线路=Cloady Germany.
# Friend-in-China priority (2026-11-09, per GPT list): PROXY is a select group
# (2026-11-25, user asked for manual switching) whose first entry is the
# fallback group 自动切换, so default behaviour stays automatic; user can tap
# any node to force it. Fallback order inside 自动切换:
# (东京亚马逊-主线路 first, 东京亚马逊-备用线路 second, 雅加达微软-主线路 third, 雅加达微软-备用线路 4th,
# 洛杉矶-主线路 5th, 洛杉矶-备用线路 6th, 洛杉矶-备用线路2 7th,
# 瑞典微软-主线路 8th, 瑞典微软-备用线路 9th, 美东-备用线路 10th, 德国-备用线路 last resort),
# DNS fake-ip + plain UDP nameservers, X/AI domains forced via proxy.
# Direct node server addresses are bare IP (client DNS must never gate the proxy dial);
# the WS node uses the domain on purpose (it must hit the CF edge, not the VPS IP).
# Server: BBR on. Backup of previous version: dedirock-clash.yaml.bak3
mixed-port: 7890
allow-lan: false
mode: rule
log-level: info
external-controller: 127.0.0.1:9090

dns:
  enable: true
  ipv6: false
  enhanced-mode: fake-ip
  fake-ip-range: 198.18.0.1/16
  fake-ip-filter:
    - "*.lan"
    - "*.local"
    - "geosite:cn"
  nameserver:
    - 1.1.1.1
    - 8.8.8.8
  fallback:
    - 1.1.1.1
    - 8.8.8.8
  nameserver-policy:
    "geosite:cn":
      - 223.5.5.5
      - 119.29.29.29

proxies:
  - name: "{NAME_TOKYO_BACKUP}"
    type: vless
    server: {TOKYO_IP}
    port: 443
    uuid: {uuid}
    udp: true
    tls: true
    servername: {REALITY_SNI}
    client-fingerprint: {REALITY_FP}
    reality-opts:
      public-key: {TOKYO_REALITY_PUBKEY}
      short-id: {TOKYO_REALITY_SHORTID}
    flow: xtls-rprx-vision
    network: tcp
  - name: "{NAME_TOKYO_MAIN}"
    type: hysteria2
    server: {TOKYO_IP}
    port: 443
    password: {hy2pass}
    sni: {TOKYO_DOMAIN}
  - name: "{NAME_JAKARTA_BACKUP}"
    type: vless
    server: {JAKARTA_IP}
    port: 443
    uuid: {uuid}
    udp: true
    tls: true
    servername: {REALITY_SNI}
    client-fingerprint: {REALITY_FP}
    reality-opts:
      public-key: {JAKARTA_REALITY_PUBKEY}
      short-id: {JAKARTA_REALITY_SHORTID}
    flow: xtls-rprx-vision
    network: tcp
  - name: "{NAME_JAKARTA_MAIN}"
    type: hysteria2
    server: {JAKARTA_IP}
    port: 443
    password: {hy2pass}
    sni: {JAKARTA_DOMAIN}
  - name: "{NAME_BACKUP}"
    type: vless
    server: {IP}
    port: 443
    uuid: {uuid}
    udp: true
    tls: true
    servername: {REALITY_SNI}
    client-fingerprint: {REALITY_FP}
    reality-opts:
      public-key: {REALITY_PUBKEY}
      short-id: {REALITY_SHORTID}
    flow: xtls-rprx-vision
    network: tcp
  - name: "{NAME_MAIN}"
    type: hysteria2
    server: {IP}
    port: 443
    ports: '20000-30000'
    hop-interval: 30
    password: {hy2pass}
    sni: {DOMAIN}
  - name: "{NAME_ANTIBLOCK}"
    type: vless
    server: {DOMAIN}
    port: 8443
    uuid: {uuid}
    udp: true
    tls: true
    servername: {DOMAIN}
    client-fingerprint: chrome
    network: ws
    ws-opts:
      path: {WS_PATH}
      headers:
        Host: {DOMAIN}
  - name: "{NAME_SWEDEN_BACKUP}"
    type: vless
    server: {SWEDEN_IP}
    port: 443
    uuid: {uuid}
    udp: true
    tls: true
    servername: {REALITY_SNI}
    client-fingerprint: {REALITY_FP}
    reality-opts:
      public-key: {SWEDEN_REALITY_PUBKEY}
      short-id: {SWEDEN_REALITY_SHORTID}
    flow: xtls-rprx-vision
    network: tcp
  - name: "{NAME_SWEDEN_MAIN}"
    type: hysteria2
    server: {SWEDEN_IP}
    port: 443
    password: {hy2pass}
    sni: {SWEDEN_DOMAIN}
  - name: "{NAME_CLOADY}"
    type: vless
    server: {CLOADY_DOMAIN}
    port: 443
    uuid: {cloady_uuid}
    udp: true
    tls: true
    servername: {CLOADY_DOMAIN}
    client-fingerprint: chrome
    network: ws
    ws-opts:
      path: {CLOADY_PATH}
      headers:
        Host: {CLOADY_DOMAIN}
  - name: "{NAME_CLOADY_DE}"
    type: vless
    server: {CLOADY_DE_DOMAIN}
    port: 443
    uuid: {cloady_de_uuid}
    udp: true
    tls: true
    servername: {CLOADY_DE_DOMAIN}
    client-fingerprint: chrome
    network: ws
    ws-opts:
      path: {CLOADY_DE_PATH}
      headers:
        Host: {CLOADY_DE_DOMAIN}

proxy-groups:
  - name: "自动切换"
    type: fallback
    url: https://www.gstatic.com/generate_204
    interval: 300
    proxies:
      - "{NAME_TOKYO_MAIN}"
      - "{NAME_TOKYO_BACKUP}"
      - "{NAME_JAKARTA_MAIN}"
      - "{NAME_JAKARTA_BACKUP}"
      - "{NAME_MAIN}"
      - "{NAME_BACKUP}"
      - "{NAME_ANTIBLOCK}"
      - "{NAME_SWEDEN_MAIN}"
      - "{NAME_SWEDEN_BACKUP}"
      - "{NAME_CLOADY}"
      - "{NAME_CLOADY_DE}"
  - name: "PROXY"
    type: select
    proxies:
      - "自动切换"
      - "{NAME_TOKYO_MAIN}"
      - "{NAME_TOKYO_BACKUP}"
      - "{NAME_JAKARTA_MAIN}"
      - "{NAME_JAKARTA_BACKUP}"
      - "{NAME_MAIN}"
      - "{NAME_BACKUP}"
      - "{NAME_ANTIBLOCK}"
      - "{NAME_SWEDEN_MAIN}"
      - "{NAME_SWEDEN_BACKUP}"
      - "{NAME_CLOADY}"
      - "{NAME_CLOADY_DE}"

rules:
  - DOMAIN-SUFFIX,x.com,PROXY
  - DOMAIN-SUFFIX,twitter.com,PROXY
  - DOMAIN-SUFFIX,twimg.com,PROXY
  - DOMAIN-SUFFIX,t.co,PROXY
  - DOMAIN-SUFFIX,openai.com,PROXY
  - DOMAIN-SUFFIX,chatgpt.com,PROXY
  - DOMAIN-SUFFIX,oaistatic.com,PROXY
  - DOMAIN-SUFFIX,oaiusercontent.com,PROXY
  - DOMAIN-SUFFIX,anthropic.com,PROXY
  - DOMAIN-SUFFIX,claude.ai,PROXY
  - DOMAIN-SUFFIX,googleapis.com,PROXY
  - DOMAIN-SUFFIX,gemini.google.com,PROXY
  - DOMAIN-SUFFIX,deepseek.com,PROXY
  - DOMAIN-SUFFIX,x.ai,PROXY
  - DOMAIN-SUFFIX,grok.com,PROXY
  - DOMAIN-SUFFIX,perplexity.ai,PROXY
  - GEOIP,PRIVATE,DIRECT
  - GEOIP,CN,DIRECT
  - MATCH,PROXY
"""
# FRIEND-ONLY version (2026-12-02, option A — user chose "只去朋友1的，自己保留"):
# Azure nodes (Jakarta/Sweden) are removed from the FRIEND subscription only.
# The user's private clash-me.yaml keeps them (it is derived from the full
# 11-node `clash` above, so do NOT remove Azure from `clash` itself).
# Build the friend copy by removing the 4 Azure proxy blocks + the 4 Azure
# names from both proxy-groups, and fix the header comment (7 nodes).
_jakarta_vless = f"""  - name: "{NAME_JAKARTA_BACKUP}"
    type: vless
    server: {JAKARTA_IP}
    port: 443
    uuid: {uuid}
    udp: true
    tls: true
    servername: {REALITY_SNI}
    client-fingerprint: {REALITY_FP}
    reality-opts:
      public-key: {JAKARTA_REALITY_PUBKEY}
      short-id: {JAKARTA_REALITY_SHORTID}
    flow: xtls-rprx-vision
    network: tcp
"""
_jakarta_hy2 = f"""  - name: "{NAME_JAKARTA_MAIN}"
    type: hysteria2
    server: {JAKARTA_IP}
    port: 443
    password: {hy2pass}
    sni: {JAKARTA_DOMAIN}
"""
_sweden_vless = f"""  - name: "{NAME_SWEDEN_BACKUP}"
    type: vless
    server: {SWEDEN_IP}
    port: 443
    uuid: {uuid}
    udp: true
    tls: true
    servername: {REALITY_SNI}
    client-fingerprint: {REALITY_FP}
    reality-opts:
      public-key: {SWEDEN_REALITY_PUBKEY}
      short-id: {SWEDEN_REALITY_SHORTID}
    flow: xtls-rprx-vision
    network: tcp
"""
_sweden_hy2 = f"""  - name: "{NAME_SWEDEN_MAIN}"
    type: hysteria2
    server: {SWEDEN_IP}
    port: 443
    password: {hy2pass}
    sni: {SWEDEN_DOMAIN}
"""
clash_friend = clash
for _blk in (_jakarta_vless, _jakarta_hy2, _sweden_vless, _sweden_hy2):
    assert _blk in clash_friend, 'Azure block not found in clash: ' + _blk.splitlines()[0]
    clash_friend = clash_friend.replace(_blk, '', 1)
# Remove the 4 Azure names from both proxy-groups (fallback + PROXY select).
for _nm in (NAME_JAKARTA_MAIN, NAME_JAKARTA_BACKUP, NAME_SWEDEN_MAIN, NAME_SWEDEN_BACKUP):
    _line = f'      - "{_nm}"\n'
    assert _line in clash_friend, 'Azure group line not found: ' + _nm
    clash_friend = clash_friend.replace(_line, '')
# Fix the header comment: drop the Azure lines, renumber Cloady (10th->6th,
# 11th->7th), drop the Azure name lines, fix the fallback-order note.
clash_friend = clash_friend.replace(
    f'# + Jakarta Azure nodes (VLESS TCP+REALITY + Hy2, {JAKARTA_IP} / {JAKARTA_DOMAIN} — 3rd/4th nodes, 2026-11-25; free tier)\n'
    f'# + Sweden Azure nodes (VLESS TCP+REALITY + Hy2, {SWEDEN_IP} / {SWEDEN_DOMAIN} — 8th/9th nodes, 2026-11-25; free tier)\n',
    '# (2026-12-02, option A: Azure Jakarta/Sweden nodes removed from the FRIEND\n'
    '# subscription only — Azure for Students is 100GB/mo free, overage $0.12/GB\n'
    '# eats the $100 credit. They stay in the user\'s private clash-me.yaml.)\n',
    1,
)
clash_friend = clash_friend.replace(
    '# 雅加达微软-主线路=Hy2, 雅加达微软-备用线路=VLESS TCP (Azure Indonesia Central, 2026-11-25),\n',
    '',
    1,
)
clash_friend = clash_friend.replace(
    '# 瑞典微软-主线路=Hy2, 瑞典微软-备用线路=VLESS TCP (Azure Sweden Central, 2026-11-25),\n',
    '',
    1,
)
clash_friend = clash_friend.replace(
    '# (东京亚马逊-主线路 first, 东京亚马逊-备用线路 second, 雅加达微软-主线路 third, 雅加达微软-备用线路 4th,\n'
    '# 洛杉矶-主线路 5th, 洛杉矶-备用线路 6th, 洛杉矶-备用线路2 7th,\n'
    '# 瑞典微软-主线路 8th, 瑞典微软-备用线路 9th, 美东-备用线路 10th, 德国-备用线路 last resort),\n',
    '# (东京亚马逊-主线路 first, 东京亚马逊-备用线路 second,\n'
    '# 洛杉矶-主线路 3rd, 洛杉矶-备用线路 4th, 洛杉矶-备用线路2 5th,\n'
    '# 美东-备用线路 6th, 德国-备用线路 last resort),\n',
    1,
)
clash_friend = clash_friend.replace('— 10th node,', '— 6th node,', 1)
clash_friend = clash_friend.replace('— 11th node,', '— 7th node,', 1)
assert '雅加达' not in clash_friend and '瑞典' not in clash_friend, 'Azure refs remain in friend clash'
assert '203.0.113.14' not in clash_friend and '203.0.113.15' not in clash_friend, 'Azure IPs remain in friend clash'
(OUT / 'dedirock-clash.yaml').write_text(clash_friend)

# PRIVATE subscription for the user only (2026-11-26): the same 11 shared
# nodes + the 2 GCP Oregon nodes (13 total). Hosted as clash-me.yaml — a
# brand-new link never shared with anyone. The shared clash.yaml,
# shadowrocket.txt and v2ray.txt are untouched (still 11 / 11 / 9 nodes).
gcp_proxies = f"""  - name: "{NAME_GCP_BACKUP}"
    type: vless
    server: {GCP_IP}
    port: 443
    uuid: {uuid}
    udp: true
    tls: true
    servername: {REALITY_SNI}
    client-fingerprint: {REALITY_FP}
    reality-opts:
      public-key: {GCP_REALITY_PUBKEY}
      short-id: {GCP_REALITY_SHORTID}
    flow: xtls-rprx-vision
    network: tcp
  - name: "{NAME_GCP_MAIN}"
    type: hysteria2
    server: {GCP_IP}
    port: 443
    password: {hy2pass}
    sni: {GCP_DOMAIN}
"""
clash_me = clash.replace(f'  - name: "{NAME_CLOADY}"', gcp_proxies + f'  - name: "{NAME_CLOADY}"', 1)
# Both proxy-groups list the Cloady node right after Sweden; insert GCP before it.
clash_me = clash_me.replace(
    f'      - "{NAME_CLOADY}"',
    f'      - "{NAME_GCP_MAIN}"\n      - "{NAME_GCP_BACKUP}"\n      - "{NAME_CLOADY}"',
)
clash_me = (
    "# PRIVATE — user only, never share (2026-11-26): same 11 shared nodes + "
    "GCP Oregon nodes (俄勒冈谷歌-主线路/备用线路), 13 nodes + 俄勒冈谷歌-中转 "
    "(dialer-proxy) + 俄勒冈谷歌-CF直连 + 法国switched-主线路/备用线路 "
    "(switched.cloud fr1, 2026-12-01, manual only), 17 proxy entries total.\n" + clash_me
)

# Dialer-proxy node for the GCP node (2026-11-26): direct dialing from the
# user's network in China to GCP Oregon (203.0.113.12) times out on both phone
# and computer, so chain it through Tokyo (the chain-landing method from the X
# post). First tried as a relay group — mihomo rejected it ("unsupported type:
# The group [俄勒冈谷歌-中转] with relay type was removed, please using
# dialer-proxy instead"), so the chain is now a NODE: GCP Hy2 whose dialer
# goes through Tokyo Hy2. Only in the private clash-me.yaml, only in the
# PROXY select list (not in 自动切换). The two direct GCP nodes stay in the
# file and will keep showing Timeout from China — the dialer-proxy node is
# the one to use.
NAME_GCP_RELAY = '俄勒冈谷歌-中转'
dialer_proxy_node = f"""  - name: "{NAME_GCP_RELAY}"
    type: hysteria2
    server: {GCP_IP}
    port: 443
    password: {hy2pass}
    sni: {GCP_DOMAIN}
    dialer-proxy: "{NAME_TOKYO_MAIN}"
"""
clash_me = clash_me.replace(f'  - name: "{NAME_CLOADY}"', dialer_proxy_node + f'  - name: "{NAME_CLOADY}"', 1)
clash_me = clash_me.replace(
    f'      - "{NAME_CLOADY_DE}"\n\nrules:',
    f'      - "{NAME_CLOADY_DE}"\n      - "{NAME_GCP_RELAY}"\n\nrules:',
    1,
)

# CF direct line for the GCP node (2026-11-27, user asked to compare it with
# the Tokyo relay): VLESS+WS+TLS via Cloudflare (same pattern as LA
# 洛杉矶-备用线路2). Origin is the GCP VM's nginx :8443 -> sing-box WS
# 127.0.0.1:10000, path /vless-ws. Only in the private clash-me.yaml, only in
# the PROXY select list (not in 自动切换, not in shadowrocket.txt / v2ray.txt).
NAME_GCP_CF = '俄勒冈谷歌-CF直连'
GCP_WS_DOMAIN = 'gcp-ws.example.com'
cf_proxy = f"""  - name: "{NAME_GCP_CF}"
    type: vless
    server: {GCP_WS_DOMAIN}
    port: 8443
    uuid: {uuid}
    udp: true
    tls: true
    servername: {GCP_WS_DOMAIN}
    client-fingerprint: chrome
    network: ws
    ws-opts:
      path: /vless-ws
      headers:
        Host: {GCP_WS_DOMAIN}
"""
clash_me = clash_me.replace(f'    dialer-proxy: "{NAME_TOKYO_MAIN}"\n  - name: "{NAME_CLOADY}"', f'    dialer-proxy: "{NAME_TOKYO_MAIN}"\n{cf_proxy}  - name: "{NAME_CLOADY}"', 1)
clash_me = clash_me.replace(
    f'      - "{NAME_GCP_RELAY}"\n\nrules:',
    f'      - "{NAME_GCP_RELAY}"\n      - "{NAME_GCP_CF}"\n\nrules:',
    1,
)

# switched.cloud nodes (2026-12-01, user: "只加给我自己那个链接"): VLESS
# REALITY (TCP 22410) + Hy2 (UDP 22411, self-signed cert -> skip-cert-verify).
# PRIVATE — only in clash-me.yaml, only in the PROXY select list (manual),
# NOT in the 自动切换 fallback (free container, 3-day Runtime, less reliable
# than the paid nodes; user taps it to try it). Server is the hostname
# fr1.switched.cloud (shared IP; the port routes to this container).
switched_proxies = f"""  - name: "{NAME_SWITCHED_BACKUP}"
    type: vless
    server: {SWITCHED_HOST}
    port: {SWITCHED_VLESS_PORT}
    uuid: {uuid}
    udp: true
    tls: true
    servername: {REALITY_SNI}
    client-fingerprint: {REALITY_FP}
    reality-opts:
      public-key: {SWITCHED_REALITY_PUBKEY}
      short-id: {SWITCHED_REALITY_SHORTID}
    flow: xtls-rprx-vision
    network: tcp
  - name: "{NAME_SWITCHED_MAIN}"
    type: hysteria2
    server: {SWITCHED_HOST}
    port: {SWITCHED_HY2_PORT}
    password: {hy2pass}
    sni: switched.local
    skip-cert-verify: true
"""
clash_me = clash_me.replace(f'  - name: "{NAME_CLOADY}"', switched_proxies + f'  - name: "{NAME_CLOADY}"', 1)
clash_me = clash_me.replace(
    f'      - "{NAME_GCP_CF}"\n\nrules:',
    f'      - "{NAME_GCP_CF}"\n      - "{NAME_SWITCHED_MAIN}"\n      - "{NAME_SWITCHED_BACKUP}"\n\nrules:',
    1,
)
(OUT / 'dedirock-clash-me.yaml').write_text(clash_me)

import qrcode
qrcode.make(tokyo_vless_uri).save(str(OUT / 'tokyo-vless.png'))
qrcode.make(tokyo_hy2_uri).save(str(OUT / 'tokyo-hy2.png'))
qrcode.make(jakarta_vless_uri).save(str(OUT / 'jakarta-vless.png'))
qrcode.make(jakarta_hy2_uri).save(str(OUT / 'jakarta-hy2.png'))
qrcode.make(sweden_vless_uri).save(str(OUT / 'sweden-vless.png'))
qrcode.make(sweden_hy2_uri).save(str(OUT / 'sweden-hy2.png'))
qrcode.make(gcp_vless_uri).save(str(OUT / 'gcp-vless.png'))
qrcode.make(gcp_hy2_uri).save(str(OUT / 'gcp-hy2.png'))
qrcode.make(vless_uri).save(str(OUT / 'dedirock-vless.png'))
qrcode.make(hy2_uri).save(str(OUT / 'dedirock-hy2.png'))
qrcode.make(ws_uri).save(str(OUT / 'dedirock-vless-ws.png'))
qrcode.make(cloady_uri).save(str(OUT / 'dedirock-cloady.png'))
qrcode.make(cloady_de_uri).save(str(OUT / 'dedirock-cloady-de.png'))

print('wrote:', OUT / 'dedirock-clash.yaml')
print('wrote:', OUT / 'dedirock-clash-me.yaml')
print('wrote:', OUT / 'dedirock-subscription.txt')
print('wrote:', OUT / 'shadowrocket.txt')
print('wrote:', OUT / 'tokyo-vless.png')
print('wrote:', OUT / 'tokyo-hy2.png')
print('wrote:', OUT / 'jakarta-vless.png')
print('wrote:', OUT / 'jakarta-hy2.png')
print('wrote:', OUT / 'sweden-vless.png')
print('wrote:', OUT / 'sweden-hy2.png')
print('wrote:', OUT / 'gcp-vless.png')
print('wrote:', OUT / 'gcp-hy2.png')
print('wrote:', OUT / 'dedirock-vless.png')
print('wrote:', OUT / 'dedirock-hy2.png')
print('wrote:', OUT / 'dedirock-vless-ws.png')
print('wrote:', OUT / 'dedirock-cloady.png')
print('wrote:', OUT / 'dedirock-cloady-de.png')
