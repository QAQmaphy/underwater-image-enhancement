# AquaVision Studio 云服务器 Docker Compose 部署指南

本项目采用**单端口一体化架构**（FastAPI 直接托管编译后的 Vue 3 静态前端），只需运行一个 Docker 容器即可对外提供完整的 Web 工作台、API、视频 H.264 编解码与历史记录持久化服务。

---

## 一、服务器前置条件

- **推荐配置**：Linux 云服务器（Ubuntu 22.04/24.04、Debian 12、Rocky/AlmaLinux 等），建议 **2 核 2 GB 以上内存**、剩余磁盘空间 ≥ 5 GB。
- **安装 Docker & Docker Compose**（若服务器已安装可跳过）：

```bash
# 海外服务器官方一键脚本：
curl -fsSL https://get.docker.com | sh

# 国内云服务器（阿里云/腾讯云/华为云）使用阿里云镜像源安装：
curl -fsSL https://get.docker.com | sh -s -- --mirror Aliyun

# 启动并设置开机自启
sudo systemctl enable --now docker
docker compose version
```

> **提示（国内拉取 Docker Hub 镜像超时时）**：可在服务器 `/etc/docker/daemon.json` 中配置你所用云厂商自带的容器镜像加速地址（阿里云/腾讯云控制台均有免费个人加速地址），然后执行 `sudo systemctl reload docker`。

---

## 二、拉取代码并一键启动

```bash
# 1. 拉取仓库代码
git clone https://github.com/QAQmaphy/underwater-image-enhancement.git
cd underwater-image-enhancement

# 2. 构建镜像并后台启动（国内默认走清华 PyPI / npmmirror 加速源）
docker compose up -d --build

# 3. 查看启动日志与健康状态（看到 healthy 即上线成功）
docker compose ps
docker compose logs -f --tail=50
```

> 若服务器在**海外**，可先创建一个 `.env` 文件切换为官方源：
> ```bash
> cat > .env << 'EOF'
> NPM_REGISTRY=https://registry.npmjs.org
> PIP_INDEX_URL=https://pypi.org/simple
> APT_MIRROR=
> EOF
> ```

---

## 三、放行云服务器防火墙 / 安全组端口

1. 登录你的云厂商控制台（阿里云安全组 / 腾讯云防火墙 / 华为云安全组），放行 **TCP `8000`** 端口（若使用 80/443 反代则放行 `80` 和 `443`）。
2. 如服务器开启了系统防火墙（`ufw` / `firewalld`），同步放行：
   ```bash
   # Ubuntu/Debian (ufw)
   sudo ufw allow 8000/tcp
   # CentOS/Rocky/Fedora (firewalld)
   sudo firewall-cmd --permanent --add-port=8000/tcp && sudo firewall-cmd --reload
   ```
3. 浏览器打开 `http://<你的服务器公网IP>:8000` 即可直接使用（手机与电脑均可访问）！

> **想直接用 `http://<服务器IP>` 不带 `:8000`？**
> 在服务器项目根目录执行：`echo "AQUA_PORT=80" >> .env && docker compose up -d`，并放行 `80` 端口即可。

---

## 四、同步本地测试图库到服务器（可选但推荐）

由于 `datasets/` 数据集（UIEB-T90 / U45 / UIEB-C60）体积较大未提交到 Git，首次部署后可在**你本地电脑**执行一次 `rsync` 或 `scp` 同步到服务器（同步完无需重启容器，刷新网页即可看到 195+ 张测试图库）：

```bash
# 在你本地电脑的项目根目录执行（把 root@你的服务器IP 和路径替换成实际值）：
rsync -avz --progress ./datasets/ root@你的服务器IP:~/underwater-image-enhancement/datasets/
```

---

## 五、绑定域名与 HTTPS（可选）

### 方式 1：使用内置 Caddy 自动申请免费 HTTPS 证书（最简单）
1. 先把你的域名 A 记录解析到服务器公网 IP，并放行安全组 `80` 和 `443` 端口。
2. 在服务器执行：
   ```bash
   echo "AQUA_DOMAIN=你的域名.com" >> .env
   docker compose --profile https up -d
   ```
   Caddy 会自动申请并续期 Let's Encrypt SSL 证书。

### 方式 2：宿主机已有 Nginx / 宝塔面板
直接参考项目内已写好的 [deploy/nginx.conf](../deploy/nginx.conf)（已预设 `client_max_body_size 200M;` 与 `proxy_read_timeout 300s;`，防止上传视频报 413/504）。

---

## 六、后续代码更新与数据备份

- **以后本地改完代码推送到 GitHub 后，服务器更新只需两行命令**（历史数据在 `./docker_data/storage/` 中，更新镜像完全不丢失）：
  ```bash
  git pull
  docker compose up -d --build
  ```
- **已内置常驻防爆盘机制**：后端启动时和每 30 分钟会自动清理超过 1 小时的调参临时预览图 `temp_preview/`，SQLite 已启用 `WAL` 并发模式。
