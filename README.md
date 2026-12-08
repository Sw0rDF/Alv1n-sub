# Alv1n-sub

自动从 **Alvin9999 高内核版** 抓取节点，**按客户端生成专属订阅**。每 10 天由 GitHub Actions 自动更新一次。

## 📡 订阅地址（按客户端选一个）

> 把 `Sw0rDF` 换成你的 GitHub 用户名。**每个客户端只用对应那一套**，避免协议不兼容报错。

### Clash Meta / Clash Verge
```
https://raw.githubusercontent.com/Sw0rDF/Alv1n-sub/main/output/sub_clash.yaml
```
（9 个 hysteria2 节点）

### v2rayN / v2rayNG
```
https://raw.githubusercontent.com/Sw0rDF/Alv1n-sub/main/output/sub_v2ray.txt
```
（9 个 hysteria2 节点）

### Shadowrocket (iPhone)
```
https://raw.githubusercontent.com/Sw0rDF/Alv1n-sub/main/output/sub_shadowrocket.txt
```
（10 个：hysteria2 + naive）

### NekoBox
```
https://raw.githubusercontent.com/Sw0rDF/Alv1n-sub/main/output/sub_neko.txt
```
（12 个：hysteria2 + juicity + naive）

### 全部节点（备用）
```
https://raw.githubusercontent.com/Sw0rDF/Alv1n-sub/main/output/sub_all.txt
```

> 国内直连 raw 可能不通，可在链接前加 `https://ghproxy.com/` 加速。

## 📦 节点来源

扫描 Alvin9999 高内核版压缩包里 **9 个工具的 `ip_Update/*.bat` 端点**，聚合全部节点：

| 协议 | 数量 | 进入哪些订阅 |
|---|---|---|
| Hysteria2 | 9 | 全部客户端 |
| Juicity | 2 | NekoBox |
| Naive | 1 | Shadowrocket / NekoBox |

> 不收录：Hysteria v1、Mieru、ShadowQUIC、VLESS(XHTTP+后量子加密)——主流客户端不支持。

## ⚙️ 工作原理

```
每10天 cron 触发
  → 从 GitLab wiki 发现最新 Chrome158_AllNew 版本
  → 3 个云盘镜像容错下载 7z + SHA512 校验
  → 解压 → 扫描各工具 ip_Update/*.bat 端点 → 逐个下载解析节点
  → 按客户端生成专属订阅(只含该客户端支持的协议)
  → 有变化才 commit
```

数据来源：[Alvin9999 高内核版](https://gitlab.com/zhifan999/fq/-/wikis/高内核版)

## ⚠️ 注意

- hysteria2 节点多为 **IPv6**，需本地网络有 IPv6 才能连。
- Alvin9999 是公益节点，**随时可能失效**，本仓库只保证"自动抓取更新"，不保证节点可用。

## 🔧 手动触发

仓库 Actions → `Update subscription` → `Run workflow`。

## ⚠️ 免责声明

节点来自公开的 Alvin9999 公益项目，仅供学习/技术研究，请遵守当地法律法规。本仓库只做自动化聚合，不维护节点可用性。公开仓库节点任何人可见，请勿放入私密节点。
