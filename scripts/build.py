#!/usr/bin/env python3
"""
alvin-sub 订阅生成脚本 (v3 - 按客户端分套)

原理: Alvin9999 每个工具目录下都有 ip_Update/ip_N.bat，每个 .bat 指向一个
"IP更新端点"(config.yaml/json)，那里才是该工具的全部节点。本脚本:
  1. 扫描解压目录里所有工具的 ip_Update/*.bat，提取端点 URL
  2. 逐个下载端点 config，按协议解析出节点 (hysteria2 / juicity / naive)
  3. 去重后，按客户端生成各自的专属订阅(只含该客户端支持的协议)

按客户端生成的订阅:
  sub_clash.txt / sub_clash.yaml      : hysteria2            -> Clash Meta / Verge
  sub_v2ray.txt                       : hysteria2            -> v2rayN / v2rayNG
  sub_shadowrocket.txt                : hysteria2 + naive    -> Shadowrocket
  sub_neko.txt                        : hysteria2+juicity+naive -> NekoBox
  sub_all.txt                         : 全部节点              -> 备用

不收录 (主流客户端不支持): hysteria(v1) / mieru / shadowquic / vless(XHTTP+后量子加密)

用法:
  python3 build.py --src <已解压的7z根目录> --out <输出目录>
  python3 build.py --7z <7z文件> --out <输出目录>
"""
import argparse
import base64
import ipaddress
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import ssl

UA = "alvin-sub/1.0"
TOOL_TYPE = {
    "clash.meta": "clash",
    "hysteria": "hysteria1",
    "hysteria2": "hysteria2",
    "juicity": "juicity",
    "mieru": "mieru",
    "naiveproxy": "naive",
    "shadowquic": "shadowquic",
    "singbox": "singbox",
    "xray": "vless",
}
TIMEOUT = 30
SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE


def http_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT, context=SSL_CTX) as r:
        return r.read().decode("utf-8", "replace")


def is_ipv6(host):
    try:
        ipaddress.IPv6Address(host)
        return True
    except ValueError:
        return False


def wrap_host(host):
    return f"[{host}]" if is_ipv6(host) else host


def parse_server(server):
    server = server.strip()
    m = re.match(r"^\[(.+?)\]:(\d+)$", server)
    if m:
        return m.group(1), int(m.group(2))
    host, port = server.rsplit(":", 1)
    return host, int(port)


def b64(text):
    return base64.b64encode(text.encode()).decode()


# ---------- 协议解析: 返回 clash 节点 dict ----------

def parse_hysteria2(text):
    cfg = json.loads(text)
    host, port = parse_server(cfg["server"])
    tls = cfg.get("tls", {})
    return {
        "name": f"hysteria2-{host}",
        "type": "hysteria2",
        "server": host,
        "port": port,
        "password": cfg.get("auth", ""),
        "sni": tls.get("sni") or None,
        "skip-cert-verify": bool(tls.get("insecure", False)),
    }


def parse_juicity(text):
    cfg = json.loads(text)
    host, port = parse_server(cfg["server"])
    return {
        "name": f"juicity-{host}",
        "type": "juicity",
        "server": host,
        "port": port,
        "uuid": cfg.get("uuid", ""),
        "password": cfg.get("password", ""),
        "sni": cfg.get("sni") or None,
        "skip-cert-verify": bool(cfg.get("allow_insecure", False)),
        "congestion-controller": cfg.get("congestion_control", "bbr"),
    }


def parse_naive(text):
    cfg = json.loads(text)
    proxy = cfg.get("proxy", "")
    m = re.match(r"^https?://([^:]+):([^@]+)@(.+):(\d+)$", proxy)
    if not m:
        return None
    user, pwd, host, port = m.group(1), m.group(2), m.group(3), int(m.group(4))
    return {
        "name": f"naive-{host}",
        "type": "naive",
        "server": host,
        "port": port,
        "username": user,
        "password": pwd,
        "sni": host,
    }


def parse_clash_yaml(text):
    """clash.meta 端点的 config.yaml, 抽 proxies 里的 hysteria2"""
    import yaml
    cfg = yaml.safe_load(text)
    out = []
    for p in cfg.get("proxies", []) or []:
        if p.get("type") == "hysteria2":
            server = p["server"]
            out.append({
                "name": f"hysteria2-{server}",
                "type": "hysteria2",
                "server": server,
                "port": p["port"],
                "password": p.get("password", ""),
                "sni": p.get("sni"),
                "skip-cert-verify": bool(p.get("skip-cert-verify")),
            })
    return out


def node_to_link(n):
    """clash 节点 dict -> 分享链接"""
    t = n["type"]
    host, port = wrap_host(n["server"]), n["port"]
    if t == "hysteria2":
        params = []
        if n.get("sni"):
            params.append(f"sni={n['sni']}")
        if n.get("skip-cert-verify"):
            params.append("insecure=1")
        q = ("?" + "&".join(params)) if params else ""
        return f"hysteria2://{n.get('password','')}@{host}:{port}{q}#{n['name']}"
    if t == "juicity":
        params = [f"sni={n['sni']}" if n.get("sni") else None,
                  f"congestion_control={n.get('congestion-controller','bbr')}",
                  "allow_insecure=1" if n.get("skip-cert-verify") else None]
        params = [p for p in params if p]
        q = ("?" + "&".join(params)) if params else ""
        return f"juicity://{n.get('uuid','')}:{n.get('password','')}@{host}:{port}{q}#{n['name']}"
    if t == "naive":
        # naive 标准分享链接: naive+https://user:pass@host:port#name
        return f"naive+https://{n.get('username','')}:{n.get('password','')}@{host}:{port}#{n['name']}"
    return None


def fetch_endpoint_nodes(url, tool):
    ptype = TOOL_TYPE.get(tool.lower())
    try:
        text = http_get(url)
    except Exception as e:
        print(f"[warn] 下载失败 {url}: {e}", file=sys.stderr)
        return []
    try:
        if ptype == "hysteria2":
            return [parse_hysteria2(text)]
        if ptype == "juicity":
            return [parse_juicity(text)]
        if ptype == "naive":
            n = parse_naive(text)
            return [n] if n else []
        if ptype == "clash":
            return parse_clash_yaml(text)
    except Exception as e:
        print(f"[warn] 解析失败 {url}: {e}", file=sys.stderr)
    return []


def collect_bat_endpoints(root):
    eps = []
    for dirpath, _dirs, files in os.walk(root):
        if os.path.basename(dirpath).lower() != "ip_update":
            continue
        tool = os.path.basename(os.path.dirname(dirpath))
        for fn in sorted(files):
            if not fn.lower().endswith(".bat"):
                continue
            try:
                content = open(os.path.join(dirpath, fn), encoding="gbk", errors="replace").read()
            except Exception:
                continue
            m = re.search(r"https://gitlab\.com/\S+?config\.(?:yaml|json)", content)
            if m:
                eps.append((tool, m.group(0)))
    return eps


# ---------- 按客户端定义订阅内容 ----------
CLIENTS = {
    "clash":        {"protocols": ["hysteria2"], "yaml": True,  "desc": "Clash Meta / Verge"},
    "v2ray":        {"protocols": ["hysteria2"], "yaml": False, "desc": "v2rayN / v2rayNG"},
    "shadowrocket": {"protocols": ["hysteria2", "naive"], "yaml": False, "desc": "Shadowrocket"},
    "neko":         {"protocols": ["hysteria2", "juicity", "naive"], "yaml": False, "desc": "NekoBox"},
    "all":          {"protocols": ["hysteria2", "juicity", "naive"], "yaml": True, "desc": "全部节点(备用)"},
}


def clash_yaml(nodes):
    clean = [{k: v for k, v in n.items() if v is not None} for n in nodes]
    proxies = json.dumps(clean, ensure_ascii=False)
    return f"""# alvin-sub 自动生成 — Clash.Meta / mihomo 订阅
# 数据来源: Alvin9999 高内核版 (各工具 ip_Update 端点聚合)
mixed-port: 7890
allow-lan: false
mode: rule
log-level: info
unified-delay: true
dns:
  enable: true
  listen: ":53"
  ipv6: true
  enhanced-mode: fake-ip
  fake-ip-range: 198.18.0.1/16
  default-nameserver: [223.5.5.5, 8.8.8.8]
  nameserver: [https://dns.alidns.com/dns-query, https://doh.pub/dns-query]
  fallback: [https://1.0.0.1/dns-query, tls://dns.google]
  fallback-filter:
    geoip: true
    geoip-code: CN
    ipcidr: [240.0.0.0/4]
proxy-providers:
  nodes:
    type: inline
    payload: {proxies}
    health-check:
      enable: true
      url: http://www.gstatic.com/generate_204
      interval: 300
proxy-groups:
  - name: 🚀 节点选择
    type: select
    use: [nodes]
    proxies: [♻️ 自动选择, DIRECT]
  - name: ♻️ 自动选择
    type: url-test
    use: [nodes]
    url: http://www.gstatic.com/generate_204
    interval: 300
    tolerance: 50
rules:
  - GEOIP,LAN,DIRECT
  - GEOIP,CN,DIRECT
  - MATCH,🚀 节点选择
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src")
    ap.add_argument("--7z", dest="sevenz")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    tmp = None
    if args.sevenz:
        tmp = tempfile.mkdtemp()
        subprocess.run(["7z", "x", args.sevenz, f"-o{tmp}", "-y"],
                       check=True, stdout=subprocess.DEVNULL)
        src = tmp
    elif args.src:
        src = args.src
    else:
        ap.error("需要 --src 或 --7z")

    root = src
    for entry in os.listdir(src):
        p = os.path.join(src, entry)
        if os.path.isdir(p) and os.path.isdir(os.path.join(p, "clash.meta")):
            root = p
            break

    endpoints = collect_bat_endpoints(root)
    print(f"[info] 发现 {len(endpoints)} 个端点", file=sys.stderr)

    # 按协议收集所有节点
    pool = {"hysteria2": [], "juicity": [], "naive": []}
    seen = set()
    for tool, url in endpoints:
        for n in fetch_endpoint_nodes(url, tool):
            k = f"{n.get('server')}:{n.get('port')}:{n.get('type')}"
            if k in seen:
                continue
            seen.add(k)
            if n["type"] in pool:
                pool[n["type"]].append(n)

    os.makedirs(args.out, exist_ok=True)

    # 按客户端生成订阅
    summary = []
    for client, cfg in CLIENTS.items():
        nodes = []
        for proto in cfg["protocols"]:
            nodes.extend(pool.get(proto, []))
        links = [node_to_link(n) for n in nodes]
        links = [l for l in links if l]
        raw = "\n".join(links) + ("\n" if links else "")
        with open(os.path.join(args.out, f"sub_{client}.txt"), "w", encoding="utf-8") as f:
            f.write(b64(raw))
        with open(os.path.join(args.out, f"sub_{client}_plain.txt"), "w", encoding="utf-8") as f:
            f.write(raw)
        if cfg["yaml"]:
            with open(os.path.join(args.out, f"sub_{client}.yaml"), "w", encoding="utf-8") as f:
                f.write(clash_yaml(nodes))
        summary.append(f"  {client}({cfg['desc']}): {len(nodes)} 节点 -> sub_{client}.txt"
                       + (" + sub_" + client + ".yaml" if cfg["yaml"] else ""))

    print("[ok] 按客户端生成订阅:")
    for s in summary:
        print(s)
    if tmp:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
