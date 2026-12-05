# sing-box Subscription Generator

Generates Clash, Shadowrocket and V2Ray subscription files (plus share URIs and
QR codes) for a small fleet of sing-box nodes running VLESS REALITY + Hysteria2.

## What it does

`gen_dedirock_sub.py` reads the node list and builds, in one run:

- `dedirock-clash.yaml` — Clash config with all nodes
- `dedirock-subscription.txt` — `vless://` + `hysteria2://` share URIs, one per line
- `shadowrocket.txt` — base64 of the subscription file (Shadowrocket subscription)
- `dedirock-vless.png` / `dedirock-hy2.png` / `dedirock-vless-ws.png` — QR codes of the share URIs

Nodes are grouped with region-first names (Tokyo / Los Angeles / Jakarta /
Sweden / Oregon / France) and a `select` PROXY group whose first entry is a
`fallback` auto-switch group, so non-technical users can switch nodes with one tap.

## Credentials

The VLESS UUID and the Hysteria2 password are **not** in this repo. They are
read at runtime from local files (`run/uuid.txt`, `run/hy2pass.txt`,
`run/cloady-uuid.txt`, ...). REALITY public keys / short-ids are client-side
public values and are stored in the script.

To use it for your own nodes, edit the node addresses / public keys at the top
of the script and put your own UUID and password in the `run/` files.
The addresses in this repo are placeholders (`203.0.113.x`, `example.com`,
`AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA` for the REALITY public keys) —
replace them with your own servers before running it.

## Requirements

- Python 3
- `qrcode` (`pip install qrcode[pil]`) — only needed for the QR code PNGs
